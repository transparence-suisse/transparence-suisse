"""Rule `private-persons` (ADR-0008 addendum): published harvest data and pages must not name
private individuals - building-pass holders, guests, secretariat staff, personal e-mail.

Checked in harvest/public/data/*.json (structurally) and the site/ sources and built pages (e-mails):

  * keys `holders`, `guest`, `guests`, `pass_holder`, `pass_holders` carrying a non-empty value
    (counts such as `holders_count` are fine - the key must match exactly);
  * key `holder` carrying a non-null value (no exemption: interest-representative holders are
    named by one register only and are withheld too, ADR-0008);
  * key `name` inside an object found under a `secretariat` / `staff` / `contact` key;
  * any `email` key (and any e-mail in HTML) whose local part looks personal: a dot-separated
    first.last pair, or one that contains tokens of a sibling `name`. Role mailboxes
    (info@, office@, publicaffairs@, ...) are not personal.

Violations are aggregated per (file, reason); the line is that of the first occurrence.
"""

from __future__ import annotations

import json
import re
from collections import OrderedDict
from pathlib import Path

from st_rules.common import Violation, line_of, published_pages, rel, unreadable

RULE = "private-persons"

BANNED_NONEMPTY = {"holders", "guest", "guests", "pass_holder", "pass_holders"}
PERSON_CONTAINERS = {"secretariat", "staff", "contact"}

# generic words that make `x.y@` a role mailbox rather than first.last
GENERIC = {
    "info", "office", "contact", "kontakt", "mail", "post", "service", "services", "admin",
    "sekretariat", "secretariat", "secretaire", "segreteria", "presse", "press", "media",
    "medien", "communication", "kommunikation", "comunicazione", "direktion", "direction",
    "geschaeftsstelle", "geschaftsstelle", "secretariat", "verband", "association", "team",
    "sekretaer", "public", "affairs", "publicaffairs", "politik", "politique", "politica",
    "no", "reply", "noreply", "webmaster", "web", "buero", "bureau", "empfang", "reception",
    "mitglieder", "membres", "bern", "zurich", "zuerich", "schweiz", "suisse", "swiss",
}
_EMAIL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]*@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
_PAIR = re.compile(r"^[a-zà-ÿ'-]{2,}\.[a-zà-ÿ'-]{2,}$")


def _ascii(s: str) -> str:
    return (s.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
            .replace("é", "e").replace("è", "e").replace("ê", "e").replace("à", "a")
            .replace("ç", "c").replace("ï", "i").replace("ô", "o"))


def personal_local_part(email: str, name: str | None = None) -> bool:
    local = email.split("@", 1)[0].strip().lower()
    if not local:
        return False
    if name:
        toks = [_ascii(t) for t in re.split(r"[\s,.\-]+", name) if len(t) >= 3]
        loc = _ascii(local)
        if sum(1 for t in toks if t in loc) >= 2:
            return True
    if not _PAIR.match(local):
        return False
    a, b = (_ascii(p) for p in local.split("."))
    return not (a in GENERIC or b in GENERIC)


def _nonempty(v) -> bool:
    return v not in (None, "", [], {}, 0, False)


def find_hits(doc) -> "OrderedDict[str, tuple[int, str]]":
    """reason -> (count, first key spelling) in document order."""
    hits: OrderedDict[str, tuple[int, str]] = OrderedDict()

    def add(reason: str, key: str) -> None:
        n, k = hits.get(reason, (0, key))
        hits[reason] = (n + 1, k)

    def walk(o, parent_key: str | None = None) -> None:
        if isinstance(o, dict):
            name = o.get("name") if isinstance(o.get("name"), str) else None
            for k, v in o.items():
                kl = k.lower()
                if kl in BANNED_NONEMPTY and _nonempty(v):
                    add(f'key "{k}" names pass holders / guests', k)
                elif kl == "holder" and _nonempty(v):
                    add(f'key "{k}" names a pass holder', k)
                elif kl == "email" and isinstance(v, str) and personal_local_part(v, name):
                    add('key "email" holds a personal e-mail address', k)
                elif kl == "name" and _nonempty(v) and (parent_key or "").lower() in PERSON_CONTAINERS:
                    add(f'key "name" inside "{parent_key}" names a staff member', k)
            for k, v in o.items():
                walk(v, k)
        elif isinstance(o, list):
            for v in o:
                walk(v, parent_key)

    walk(doc)
    return hits


def check_json(path: Path, root: Path) -> list[Violation]:
    try:
        text = path.read_text(encoding="utf-8")
        doc = json.loads(text)
    except (OSError, ValueError) as e:
        return [unreadable(RULE, rel(path, root), e)]
    out: list[Violation] = []
    for reason, (n, key) in find_hits(doc).items():
        m = re.search(r'"%s"\s*:' % re.escape(key), text)
        out.append(Violation(RULE, rel(path, root), line_of(text, m.start()) if m else 1,
                             f"{n} occurrence(s): {reason} (ADR-0008 addendum)"))
    return out


def check_html(path: Path, root: Path) -> list[Violation]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, ValueError) as e:
        return [unreadable(RULE, rel(path, root), e)]
    out: list[Violation] = []
    seen = 0
    first = None
    for m in _EMAIL.finditer(text):
        if personal_local_part(m.group(0)):
            seen += 1
            first = first or m.start()
    if seen:
        out.append(Violation(RULE, rel(path, root), line_of(text, first),
                             f"{seen} personal e-mail address(es) in page (ADR-0008 addendum)"))
    return out


def check(root: Path) -> list[Violation]:
    pub = root / "harvest/public"
    out: list[Violation] = []
    data = pub / "data"
    for p in sorted(data.glob("*.json")) if data.is_dir() else []:
        out += check_json(p, root)
    for p in published_pages(root):
        out += check_html(p, root)
    return out
