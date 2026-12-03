"""Cross-register organisation matching — Python port of ``harvest/scripts/lib/orgmatch.mjs``.

Why this exists: a false organisation join becomes a false statement about a named person. The
Lobbyrinth matcher grew from a first version that accepted one shared token (six false pairings
in eighteen named cases) into a conservative rule set, pinned by regression tests:

* the shorter name must be (nearly) wholly contained in the longer one, which may add at most one
  distinctive word;
* category words (``GENERIC``: Verband, Allianz, Consulting, Schweiz, ...) never identify;
* a PLACE is a disqualifier, never a key: a place present on one side only means two different
  bodies ("Hauseigentümerverband Zürich" is the cantonal section, not the national body);
* a name reducing to a single distinctive token only matches a longer name that literally
  contains it;
* a trailing comma segment is stripped only when it is a postal address.

Known defect NOT reproduced (ADR-0012): the JS ``beforeAddress`` dropped any trailing segment of
at most two words that contained a place, so ", Sektion Basel" was removed *before* the canton
guard ran and "SAC, Sektion Basel" joined the national "SAC". Here a tail counts as an address only
if EVERY word of it is a place/postcode/street word; "Sektion Basel" is a scope, not an address.

No dependency on :mod:`sl_resolution.text` (which imports this module).
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

__all__ = [
    "GENERIC",
    "before_address",
    "blocked",
    "address_places",
    "keys",
    "legal_form",
    "norm",
    "surname_lexicon",
    "places_in",
    "same_body",
]


def norm(x: str | None) -> str:
    """Lowercase, strip diacritics, keep ``[a-z0-9 ]`` only, collapse whitespace."""
    if not x:
        return ""
    decomposed = unicodedata.normalize("NFKD", x.casefold())
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", stripped)).strip()


GENERIC: frozenset[str] = frozenset(
    {
        # legal forms and country words
        "ag", "sa", "gmbh", "sarl", "sagl", "srl", "holding", "schweiz", "schweizer",
        "schweizerische", "schweizerischer", "schweizerischen", "suisse", "suisses", "suissa",
        "svizzera", "svizzero", "swiss", "nationale", "national", "sektion", "section", "sezione",
        # structural words every Swiss body's name contains
        "verband", "verein", "vereinigung", "association", "federation", "dachverband",
        "fachverband", "organisation", "organisations", "stiftung", "fondation", "group", "gruppe",
        "allianz", "alliance", "union", "kammer", "gesellschaft", "genossenschaft", "institut",
        "institute", "office", "buro", "bureau", "zentrum", "centre", "konferenz", "conference",
        "komitee", "comite", "forum", "netzwerk", "network", "plattform", "plateforme",
        # service words shared by unrelated firms
        "consulting", "conseil", "conseils", "communications", "kommunikation", "partner",
        "partners", "company", "international", "internationale", "public", "affairs",
        "geschaftsfuhrer", "geschaftsfuhrerin", "president", "prasident", "sekretariat",
        "secretariat",
        # linguistic regions are structural, not places
        "romande", "romand", "romandie",
        # grammar
        "und", "der", "die", "das", "den", "des", "von", "fur", "mit", "aus", "pour", "avec",
        "dans", "les", "del", "della", "per", "con",
        # --- additions over orgmatch.mjs (found on the merged ledger, see resolution_report.md) ---
        # generic words of firms/consortia/territories that identified nothing on their own
        "unternehmen", "unternehmung", "entreprise", "entreprises", "impresa", "switzerland",
        "interessengemeinschaft", "groupement", "arbeitsgemeinschaft", "arge", "konsortium",
        "consortium", "consorzio", "sas", "landschaft", "stadt", "ausserrhoden", "innerrhoden",
        "ingenieurgemeinschaft", "gemeinschaft",
    }
)  # fmt: skip

# Words that cannot identify a body on their own ("Auto AG Uri" reduces to {auto}).
WEAK_ALONE: frozenset[str] = frozenset(
    {
        "auto", "energie", "energy", "medien", "media", "sport", "kultur", "culture", "gesundheit",
        "sante", "wasser", "digital", "mobil", "mobilite", "natur", "nature", "umwelt", "bildung",
        "jugend", "familie", "famille", "wohnen", "bauen", "handel", "verkehr", "technik",
        "technique", "wissen", "zukunft", "schweizerinnen", "burger", "citoyens", "suisses",
        # sector words shared by unrelated firms ("BAP Ingenieure AG" vs "BBS Ingenieure AG")
        "architekten", "architekt", "architectes", "ingenieure", "ingenieurs", "informatik",
        "immobilien", "treuhand", "versicherung", "versicherungen", "logistik", "bau", "beratung",
        "elektro", "electronics", "engineering", "services", "solutions", "systems", "invest",
        "technologies", "finanz", "capital", "planer", "estate", "management",
        # units and professions, not bodies ("Generalsekretariat", "Avocate, Bienne")
        "generalsekretariat", "geschaftsstelle", "direktion", "departement", "avocate", "avocat",
        "anwalt", "rechtsanwalt", "rechtsanwalte", "anwaltskanzlei", "notar", "notaire", "praxis",
    }
)  # fmt: skip

# Place names are matched on normalised (diacritic-free) words.
_PLACE_WORDS = (
    r"aargau|aargauer|aargauisch\w*|appenzell|basel|baselland|baselstadt|basler|bern|berne|berna|"
    r"berner|bernisch\w*|bernois|freiburg|fribourg|fribourgeois|freiburger|genf|geneve|ginevra|"
    r"genevois|glarus|glarner|zuricher|graubunden|bundner|jura|jurassi\w*|luzern|lucerne|luzerner|"
    r"neuenburg|neuchatel|neuchatelois|nidwalden|nidwaldner|obwalden|obwaldner|schaffhausen|"
    r"schaffhauser|schwyz|schwyzer|solothurn|solothurner|stgallen|gallen|galler|tessin|ticino|"
    r"ticinese|thurgau|thurgauer|uri|urner|waadt|vaud|vaudois|wallis|valais|walliser|valaisan|zug|"
    r"zuger|zurich|zurcher|lausanne|lugano|winterthur|biel|bienne|chur|sion|olten|aarau|"
    r"liechtenstein|ostschweiz|zentralschweiz|nordwestschweiz|westschweiz|mittelland|seeland|"
    r"oberland|unterland|emmental|engadin|rheintal"
)
PLACE = re.compile(rf"\b({_PLACE_WORDS})\b")

# Words that may accompany a place inside an address-like tail ("Basel-Stadt", "St. Gallen").
_PLACE_MODIFIERS = frozenset({"st", "sankt", "san", "stadt", "land", "landschaft", "city",
                              "ausserrhoden", "innerrhoden", "kanton", "canton"})  # fmt: skip

_STREET = re.compile(
    r"(\w*strasse|\w*gasse|\w*platz|\w*weg)\b|"
    r"\b(str|route|rue|avenue|chemin|via|piazza|case postale|casella|postfach|c o)\b"
)
_POSTCODE = re.compile(r"^\s*\d{4,5}\b")


def _is_place_word(w: str) -> bool:
    return bool(PLACE.fullmatch(w))


def _is_address_tail(tail: str) -> bool:
    """True if a comma-separated tail is a postal address / bare place, never a scope word."""
    n = norm(tail)
    if not n:
        return True
    if _POSTCODE.match(n) or _STREET.search(n):
        return True
    words = n.split()
    if len(words) > 3:
        return False
    # EVERY word must be a place (or a place modifier); "Sektion Basel" has the scope word
    # "sektion" and is therefore NOT an address (ADR-0012 defect).
    return any(_is_place_word(w) for w in words) and all(
        _is_place_word(w) or w in _PLACE_MODIFIERS or w.isdigit() for w in words
    )


# "ARGE Nordrampe c/o EWA-energieUri AG", "Groupement SG p.a. Gruner Stucky SA": what follows is
# a DIFFERENT organisation (the member/host), never part of this body's name.
_CARE_OF = re.compile(r"\s+(?:c/o|c\.o\.|p\.\s?a\.|z\.h\.)\s+", re.IGNORECASE)


def before_address(x: str | None) -> str:
    """Strip a ``c/o`` host and trailing postal-address segments ("..., 3000 Bern")."""
    parts = _CARE_OF.split(str(x or ""), maxsplit=1)[0].split(",")
    while len(parts) > 1 and _is_address_tail(parts[-1]):
        parts.pop()
    return ",".join(parts)


def address_places(x: str | None) -> set[str]:
    """Places named in the STRIPPED address tail ("Keller AG, Basel" -> {"basel"})."""
    full = str(x or "")
    kept = before_address(full)
    tail = full[len(kept):]
    return {w for w in norm(tail).split(" ") if w and _is_place_word(w)}


def places_in(x: str | None) -> set[str]:
    return {w for w in norm(before_address(x)).split(" ") if w and _is_place_word(w)}


def keys(x: str | None) -> set[str]:
    """Distinctive tokens: length >= 4, not generic, not a place."""
    return {
        w
        for w in norm(before_address(x)).split(" ")
        if len(w) >= 4 and w not in GENERIC and not _is_place_word(w)
    }


# Standalone organisation-FORM words: two names with different, non-nested form words are
# different bodies ("Verband öffentlicher Verkehr" vs "IG Öffentlicher Verkehr"; "Forum des
# consommateurs" vs "Fédération romande des consommateurs").
_FORM_WORDS = frozenset({
    "verband", "verein", "vereinigung", "stiftung", "fondation", "genossenschaft", "gruppe",
    "institut", "kommission", "commission", "konferenz", "conference", "forum", "komitee",
    "comite", "federation", "association", "allianz", "alliance", "interessengemeinschaft",
    "gesellschaft", "kammer", "dachverband", "fachverband",
})  # fmt: skip
_STOP = frozenset({"the", "of", "for", "and", "de", "la", "le", "du", "et", "di", "da", "u", "d", "l"})


def short_ids(x: str | None) -> set[str]:
    """Acronyms and numbers: tokens too short to be ``keys`` but that DO identify a body."""
    out = set()
    for w in norm(before_address(x)).split(" "):
        if not w or w in GENERIC or w in _STOP or _is_place_word(w) or w in _FORM_WORDS:
            continue
        if w.isdigit() or 2 <= len(w) <= 3:
            out.add(w)
    return out


def leading_acronym(x: str | None) -> str:
    """First word if it is a short non-generic token ("BK (PARL,BR,BK)" -> "bk")."""
    words = norm(before_address(x)).split(" ")
    w = words[0] if words else ""
    ok = 2 <= len(w) <= 3 and w not in GENERIC and w not in _STOP and not _is_place_word(w)
    return w if ok and not w.isdigit() else ""


_CONSORTIUM = frozenset({"groupement", "arge", "consorzio", "consortium", "konsortium",
                         "ingenieurgemeinschaft", "arbeitsgemeinschaft", "gemeinschaft"})  # fmt: skip


def _is_consortium(x: str | None) -> bool:
    return any(w in _CONSORTIUM for w in norm(before_address(x)).split(" "))


def _conflict(a: set[str], b: set[str]) -> bool:
    """Both sides name something, and neither is nested in the other."""
    return bool(a) and bool(b) and not (a <= b or b <= a)


def _form_words(x: str | None) -> set[str]:
    return {w for w in norm(before_address(x)).split(" ") if w in _FORM_WORDS}


# --- blocking rules added after the UID-oracle audit (docs/merge/audit_orgmatch.md) -----------
# All three audit false merges shared ONE family-name token and differed in legal form or first
# name ("F.G. Pfister Stiftung" / "Pfister & Netzwerk", "H. Theiler GmbH" / "Theiler Landschaft
# GmbH", "Rahn AG" / "Rahn-Stiftung"). These rules only ever BLOCK; they never add a match.

# Legal-form classes; the DE/FR/IT spellings of one form are the same class (AG == SA).
_FORM_CLASS: dict[str, str] = {}
for _cls, _ws in {
    "ag": ("ag", "aktiengesellschaft", "sa", "societe anonyme", "societa anonima", "spa"),
    "gmbh": ("gmbh", "sarl", "sagl", "srl", "societe a responsabilite limitee",
             "gesellschaft mit beschrankter haftung", "societa a responsabilita limitata"),
    "stiftung": ("stiftung", "fondation", "fondazione"),
    "verein": ("verein", "association", "associazione"),
    "genossenschaft": ("genossenschaft", "cooperative", "cooperativa", "societe cooperative",
                       "societa cooperativa"),
    "kg": ("kg", "kommanditgesellschaft", "societe en commandite"),
    "kollektiv": ("kollektivgesellschaft", "snc", "societe en nom collectif", "ohg"),
    "einzel": ("einzelfirma", "entreprise individuelle"),
}.items():
    for _w in _ws:
        _FORM_CLASS[_w] = _cls
_FORM_PHRASES = sorted((w for w in _FORM_CLASS if " " in w), key=len, reverse=True)
# Abbreviated suffix forms are dropped from the distinctive-token set; word forms (Stiftung,
# Verein, Genossenschaft, ...) stay in it because they are part of the name.
_SUFFIX_ABBR = frozenset({"ag", "sa", "gmbh", "sarl", "sagl", "srl", "kg", "ohg", "snc", "spa",
                          "llc", "ltd", "inc", "plc", "co", "se"})  # fmt: skip


def legal_form(x: str | None) -> frozenset[str]:
    """Legal-form classes explicitly present in a label (empty set = none stated)."""
    n = " " + norm(before_address(x)) + " "
    out = set()
    for ph in _FORM_PHRASES:
        if f" {ph} " in n:
            out.add(_FORM_CLASS[ph])
            n = n.replace(f" {ph} ", " ")
    out.update(_FORM_CLASS[w] for w in n.split() if w in _FORM_CLASS and " " not in w)
    return frozenset(out)


def _name_tokens(x: str | None) -> frozenset[str]:
    """Normalised tokens minus abbreviated legal-form suffixes (Muster AG == Muster SA)."""
    n = norm(re.sub(r"\([^)]*\)", " ", before_address(x)))
    for ph in _FORM_PHRASES:
        n = re.sub(rf"\b{ph}\b", " ", n)
    return frozenset(w for w in n.split() if w not in _SUFFIX_ABBR)


def _repo_data_dir() -> Path:
    env = os.environ.get("ST_HARVEST_DATA")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[4] / "harvest" / "public" / "data"


@lru_cache(maxsize=1)
def surname_lexicon() -> frozenset[str]:
    """Normalised family names (>= 4 letters) of parliamentarians, current and former.

    Read from harvest/public/data/{former_members,politicians}.json; empty when the files are
    absent (the capitalised-initial heuristic in :func:`_surname_like` still applies).
    """
    d = _repo_data_dir()
    names: set[str] = set()
    try:
        for m in json.loads((d / "former_members.json").read_text()).get("members", []):
            names.add(m.get("last_name") or "")
    except (OSError, ValueError, AttributeError):
        pass
    try:
        for m in json.loads((d / "politicians.json").read_text()):
            names.add(m.get("last_name") or "")
    except (OSError, ValueError, AttributeError):
        pass
    out: set[str] = set()
    for nm in names:
        for w in norm(nm).split():
            if len(w) >= 4 and w not in GENERIC and w not in WEAK_ALONE and not _is_place_word(w):
                out.add(w)
    return frozenset(out)


_INITIALS = re.compile(r"^\s*((?:[A-ZÀ-Ý][A-Za-zà-ÿ]?\.(?:\s?-\s?|\s)?)+)(?=\S)")


def _initials(x: str | None) -> tuple[str, ...]:
    """Leading dotted initials ("F.G. Pfister" -> ("f", "g")), () if none."""
    m = _INITIALS.match(before_address(x))
    if not m:
        return ()
    return tuple(c.lower() for c in re.findall(r"[A-ZÀ-Ý]", m.group(1)))


def _surname_like(tok: str, *labels: str | None) -> bool:
    """Lexicon surname, or a token a label places right after dotted initials."""
    if tok in surname_lexicon():
        return True
    for x in labels:
        n = norm(before_address(x)).split()
        if _initials(x) and tok in n[1:3]:
            return True
    return False


def blocked(a: str | None, b: str | None) -> bool:
    """True if a surname / legal-form / first-name rule forbids merging these two labels."""
    ta, tb = _name_tokens(a), _name_tokens(b)
    fa, fb = legal_form(a), legal_form(b)
    # (b) both name a legal form, the forms differ, and the name tokens are not identical
    if fa and fb and fa != fb and ta != tb:
        return True
    # (c) different leading initials before the same surname; or initials on one side only
    ia, ib = _initials(a), _initials(b)
    ka, kb = keys(a), keys(b)
    shared = ka & kb
    if ia and ib and ia != ib and ia[0] != ib[0]:
        return True
    # (a) the only distinctive token in common is a personal surname and the names differ
    if len(shared) == 1 and ta != tb:
        tok = next(iter(shared))
        if _surname_like(tok, a, b):
            return True
    return False


def same_body(
    a: str | None, b: str | None, *, common: frozenset[str] | set[str] = frozenset()
) -> bool:
    """Conservative: are these two names the same organisation? Under-counts by design.

    Differences from orgmatch.mjs, all tightenings found by reading merged clusters of the real
    ledger: the shorter name must be WHOLLY contained (was >= 60%: "Kommission für Denkmalpflege"
    joined "Kommission für Frauenfragen"); a two-key name tolerates no extra word; acronyms,
    numbers and form words (Verband / IG / Forum / Fédération) must not point at different
    bodies; ``common`` (optional) are tokens too frequent in the corpus to identify anything,
    and a match resting only on them is rejected.
    """
    if not a or not b:
        return False
    if norm(a) == norm(b):
        return True
    if blocked(a, b):
        return False
    if places_in(a) != places_in(b):
        return False  # a place on one side only means two different bodies
    # Two different head offices ("Keller AG, Basel" / "Keller AG, Bern") are two firms; a head
    # office on one side only is the usual register spelling and stays compatible.
    pa, pb = address_places(a), address_places(b)
    if pa and pb and pa != pb:
        return False
    if norm(before_address(a)) == norm(before_address(b)):
        return True  # identical once a c/o host or a postal address is removed
    ka, kb = keys(a), keys(b)
    if not ka or not kb:
        return False
    if len(ka) == 1 and next(iter(ka)) in WEAK_ALONE:
        return False
    if len(kb) == 1 and next(iter(kb)) in WEAK_ALONE:
        return False
    short, long_ = (ka, kb) if len(ka) <= len(kb) else (kb, ka)
    shared = short & long_
    if shared != short:
        return False
    if common and shared <= set(common):
        return False
    if _is_consortium(a) != _is_consortium(b):
        return False  # a bidding consortium is not its member firm
    ids_a, ids_b = short_ids(a), short_ids(b)
    if _conflict(ids_a, ids_b) or _conflict(_form_words(a), _form_words(b)):
        return False
    la, lb = leading_acronym(a), leading_acronym(b)
    if la and lb and la != lb:
        return False  # "BK (...)" vs "BR (...)": different leading acronyms, different bodies
    if len(short) == 1 and len(ids_a | ids_b) >= 3:
        return False  # one shared word plus several unexplained acronyms ("T-FORCE" / "US Air Force FMS")
    extras = len(long_) - len(shared)
    if len(short) == 1 and extras > 0:
        na, nb = norm(before_address(a)), norm(before_address(b))
        sh, lo = (na, nb) if len(na) <= len(nb) else (nb, na)
        return lo.startswith(sh) or f" {sh} " in lo or lo.endswith(f" {sh}")
    if len(short) == 2:
        return extras == 0
    return extras <= 1
