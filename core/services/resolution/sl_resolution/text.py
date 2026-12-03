"""Text utilities for multilingual Swiss entity matching.

Three primitives the matcher needs:
  - normalization (fold diacritics, drop titles / legal-form suffixes, canonicalize),
  - a phonetic key (Kölner Phonetik — suits German/Swiss surnames well, deterministic),
  - string similarity (Jaro–Winkler + token Jaccard).

All deterministic and dependency-free, so resolution is reproducible (ADR 0001).
"""

from __future__ import annotations

import re
import unicodedata

from sl_resolution.orgmatch import before_address

# Honorifics / academic titles stripped from person names before matching.
_PERSON_TITLES = {
    "dr", "prof", "med", "phil", "iur", "rer", "nat", "lic", "dipl", "ing",
    "mba", "msc", "bsc", "mr", "mrs", "ms", "herr", "frau", "m", "mme",
}
# Legal-form tokens stripped from organisation names before matching.
_ORG_SUFFIXES = {
    "ag", "sa", "gmbh", "sarl", "sagl", "srl", "llc", "ltd", "inc", "co",
    "ohg", "kg", "kgaa", "se", "scrl", "genossenschaft", "cooperative",
    # DE/FR/IT legal forms and their common abbreviations ("S.A." is collapsed to "sa" first)
    "aktiengesellschaft", "sarl", "gmbh", "sagl", "spa", "snc", "kollektivgesellschaft",
    "plc", "limited", "corp", "corporation",
}
# Multi-word legal forms, removed as phrases on the folded string (DE/FR/IT).
_ORG_SUFFIX_PHRASES = (
    "gesellschaft mit beschrankter haftung",
    "societe anonyme",
    "societe a responsabilite limitee",
    "societe a responsabilite limite",
    "societe cooperative",
    "societa anonima",
    "societa a garanzia limitata",
    "societa cooperativa",
    "societa in nome collettivo",
)
# Dotted abbreviations such as "S.A.", "S.à r.l.", "A.G." lose their dots before folding.
_DOTTED_ABBR = re.compile(r"\b(?:[^\W\d_]\.\s?){2,}")
_SARL_SPACED = re.compile(r"\bs\.?\s?[aà]\.?\s?r\.?\s?l\b\.?", re.IGNORECASE)
# Surname particles, kept but flagged (affect blocking, not equality).
_PARTICLES = {"von", "van", "de", "der", "den", "della", "di", "da", "du", "le", "la"}

_NON_WORD = re.compile(r"[^a-z0-9\s]")
_WS = re.compile(r"\s+")
# Parenthetical qualifiers / acronyms, e.g. "Gewerbeverband (sgv)" or "Berggebiete (SAB)".
# Dropping them collapses suffix variants of the same org without touching the distinguishing
# stem, so it never merges genuinely different names (e.g. Gemeinde- vs Gewerbeverband).
_PARENS = re.compile(r"\([^)]*\)")


def fold(text: str) -> str:
    """Lowercase, strip diacritics, drop punctuation, collapse whitespace."""
    decomposed = unicodedata.normalize("NFKD", text)
    no_marks = "".join(c for c in decomposed if not unicodedata.combining(c))
    lowered = no_marks.casefold()
    # German ß already folded to 'ss' by casefold; normalise common ligatures.
    cleaned = _NON_WORD.sub(" ", lowered)
    return _WS.sub(" ", cleaned).strip()


# Swiss places (cities + cantons, multilingual) used to strip trailing location qualifiers
# from organisation names, e.g. "Movendo, Bern" → "Movendo". Conservative on purpose: only an
# exact trailing-segment match is stripped, so company names containing commas are left intact.
_SWISS_PLACES: frozenset[str] = frozenset(
    fold(p)
    for p in (
        "Bern", "Berne", "Berna", "Zürich", "Zurich", "Zurigo", "Genève", "Geneva", "Genf",
        "Ginevra", "Basel", "Bâle", "Basilea", "Lausanne", "Luzern", "Lucerne", "Lucerna",
        "Lugano", "Winterthur", "St. Gallen", "St Gallen", "Sankt Gallen", "San Gallo", "Aarau",
        "Chur", "Coire", "Sion", "Sitten", "Fribourg", "Freiburg", "Neuchâtel", "Neuenburg",
        "Bellinzona", "Frauenfeld", "Liestal", "Schaffhausen", "Soleure", "Solothurn", "Zug",
        "Glarus", "Sarnen", "Stans", "Altdorf", "Schwyz", "Herisau", "Appenzell", "Delémont",
        "Unterägeri", "Wettingen", "Köniz", "Thun", "Biel", "Bienne", "La Chaux-de-Fonds",
        # cantons
        "Aargau", "Appenzell Ausserrhoden", "Appenzell Innerrhoden", "Basel-Landschaft",
        "Basel-Stadt", "Graubünden", "Jura", "Nidwalden", "Obwalden", "Schwyz", "Tessin",
        "Thurgau", "Uri", "Waadt", "Wallis", "Vaud", "Valais", "Ticino", "Genf",
    )
)


def normalize_person(label: str) -> str:
    tokens = [t for t in fold(label).split() if t not in _PERSON_TITLES]
    return " ".join(tokens)


def _strip_trailing_place(label: str) -> str:
    """Drop a trailing ", <Place>" qualifier when the segment is a known Swiss city/canton."""
    if "," in label:
        head, _, tail = label.rpartition(",")
        if head.strip() and fold(tail) in _SWISS_PLACES:
            return head.strip()
    return label


def _collapse_dotted(label: str) -> str:
    label = _SARL_SPACED.sub("sarl", label)
    return _DOTTED_ABBR.sub(lambda m: re.sub(r"[.\s]", "", m.group(0)), label)


def normalize_org(label: str) -> str:
    """Canonical comparison form of an organisation name.

    Drops parenthetical acronyms, a trailing *address* segment (postcode / street / bare place:
    "Pro Familia Suisse, Berne"), and legal-form words (AG, SA, S.A., Sàrl, GmbH, "société
    anonyme", ...). A scope segment such as ", Sektion Basel" is NEVER dropped: it distinguishes
    a cantonal section from the national body (ADR-0012).
    """
    without_parens = _PARENS.sub(" ", label)
    cleaned = _strip_trailing_place(before_address(_collapse_dotted(without_parens.strip())))
    folded = fold(cleaned)
    for phrase in _ORG_SUFFIX_PHRASES:
        if phrase in folded:
            folded = re.sub(rf"\b{phrase}\b", " ", folded)
    tokens = [t for t in folded.split() if t not in _ORG_SUFFIXES]
    return " ".join(tokens)


def surname_token(label: str) -> str:
    """Best-effort surname: last non-particle token (Swiss/European name order)."""
    tokens = [t for t in normalize_person(label).split() if t not in _PARTICLES]
    return tokens[-1] if tokens else ""


# --- Kölner Phonetik (Cologne phonetics) ---
def cologne(word: str) -> str:
    """Phonetic code for a (folded) German word. Returns digits; equal codes ≈ sound alike."""
    w = fold(word).replace(" ", "")
    if not w:
        return ""
    codes: list[str] = []
    n = len(w)
    for i, ch in enumerate(w):
        prev = w[i - 1] if i > 0 else ""
        nxt = w[i + 1] if i + 1 < n else ""
        code = _cologne_char(ch, prev, nxt, i == 0)
        if code is not None:
            codes.append(code)
    # Collapse consecutive duplicates, then drop all '0' except a leading one.
    collapsed: list[str] = []
    for c in codes:
        if not collapsed or collapsed[-1] != c:
            collapsed.append(c)
    result = collapsed[:1] + [c for c in collapsed[1:] if c != "0"]
    return "".join(result)


def _cologne_char(ch: str, prev: str, nxt: str, first: bool) -> str | None:
    if ch in "aeijouy":
        return "0"
    if ch in "hw":
        return None
    if ch == "b" or (ch == "p" and nxt != "h"):
        return "1"
    if ch in "dt" and nxt not in "csz":
        return "2"
    if ch in "fvw" or (ch == "p" and nxt == "h"):
        return "3"
    if ch in "gkq":
        return "4"
    if ch == "c":
        if first and nxt in "ahkloqrux":
            return "4"
        if nxt in "ahkoqux" and prev not in "sz":
            return "4"
        return "8"
    if ch == "x":
        return "48" if prev not in "ckq" else "8"
    if ch == "l":
        return "5"
    if ch in "mn":
        return "6"
    if ch == "r":
        return "7"
    if ch in "sz" or (ch in "dt" and nxt in "csz") or (ch == "c" and (first or prev in "sz")):
        return "8"
    return None


# --- similarity ---
def jaro(s1: str, s2: str) -> float:
    if s1 == s2:
        return 1.0
    if not s1 or not s2:
        return 0.0
    match_distance = max(len(s1), len(s2)) // 2 - 1
    s1_matches = [False] * len(s1)
    s2_matches = [False] * len(s2)
    matches = 0
    for i, c1 in enumerate(s1):
        start = max(0, i - match_distance)
        end = min(i + match_distance + 1, len(s2))
        for j in range(start, end):
            if not s2_matches[j] and s2[j] == c1:
                s1_matches[i] = s2_matches[j] = True
                matches += 1
                break
    if matches == 0:
        return 0.0
    k = 0
    transpositions = 0
    for i in range(len(s1)):
        if s1_matches[i]:
            while not s2_matches[k]:
                k += 1
            if s1[i] != s2[k]:
                transpositions += 1
            k += 1
    t = transpositions / 2
    return (matches / len(s1) + matches / len(s2) + (matches - t) / matches) / 3


def jaro_winkler(s1: str, s2: str, prefix_weight: float = 0.1) -> float:
    j = jaro(s1, s2)
    prefix = 0
    for c1, c2 in zip(s1, s2, strict=False):
        if c1 == c2:
            prefix += 1
        else:
            break
        if prefix == 4:
            break
    return j + prefix * prefix_weight * (1 - j)


def token_jaccard(s1: str, s2: str) -> float:
    t1, t2 = set(s1.split()), set(s2.split())
    if not t1 or not t2:
        return 0.0
    return len(t1 & t2) / len(t1 | t2)
