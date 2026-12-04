"""Rule `contact-details`: published harvest data must carry no e-mail addresses and no Swiss
phone numbers in any string value (organisation names, hosts, notes).

E-mail addresses and phone numbers belong to secretariat staff and individuals, not to the
bodies we name. The producers strip them (harvest/scripts/lib/scrub.mjs); this rule makes a
re-harvest that brings them back fail the check. There is deliberately no allowlist.

Checked: harvest/public/data/*.json and *.json.gz (simap award notices), and, when given, the
ledger snapshot. In the gz files the `authority` label is also checked for street addresses
and postal boxes (a procuring body is named, not located). Violations are aggregated per
file; the line is that of the first occurrence.
"""

from __future__ import annotations

import gzip
import json
import re
from collections.abc import Iterator
from pathlib import Path

from st_rules.common import Violation, line_of, rel, unreadable

RULE = "contact-details"

_EMAIL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._%+-]*@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
# +41 21 625 90 30 / 0041 21 ... / 021 625 90 30 / 021.625.90.30 (separators required for the
# national form so plain digit ids do not match)
_PHONE_INTL = re.compile(r"(?<![\w])(?:\+|00)41[\s().\-/]*\d(?:[\s().\-/]*\d){7,9}(?!\d)")
_PHONE_CH = re.compile(r"(?<![\w.])0\d{2}[\s./-]\d{3}[\s./-]\d{2}[\s./-]\d{2}(?![\w])")


_STREET = re.compile(
    r"[^\W\d_.'-]*(?:strasse|straße|gasse|weg|platz|allee)\s*\d+[a-z]?"       # Dorfstrasse 74
    r"|\b(?:Via|Rue|Avenue|Chemin|Route|Strada|Viale|Piazza)\s+[^\d,;]{1,40}?\s\d+[a-z]?\b"
    r"|\b(?:Postfach|Case postale|Casella postale)\b", re.I)


def find_street_hits(text: str) -> Iterator[tuple[str, str]]:
    for m in _STREET.finditer(text):
        yield "street address / postal box", m.group(0)


def find_hits(text: str) -> Iterator[tuple[str, str]]:
    """Yield (kind, matched text) for each contact detail found in a string."""
    for m in _EMAIL.finditer(text):
        yield "e-mail address", m.group(0)
    for rx in (_PHONE_INTL, _PHONE_CH):
        for m in rx.finditer(text):
            yield "phone number", m.group(0)


# Identifier fields of the ledger snapshot: UUIDs and hashes contain number runs that can look like phones.
_ID_KEYS = frozenset({"id", "content_key", "content_sha256", "retracts"})


def _strings(node, skip: frozenset = frozenset()) -> Iterator[str]:
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for k, v in node.items():
            if k not in skip:
                yield from _strings(v, skip)
    elif isinstance(node, list):
        for v in node:
            yield from _strings(v, skip)


def _authorities(node) -> Iterator[str]:
    """Values of `authority` keys anywhere in the document (the procuring body's label)."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "authority" and isinstance(v, str):
                yield v
            else:
                yield from _authorities(v)
    elif isinstance(node, list):
        for v in node:
            yield from _authorities(v)


def _scan(doc, text: str, name: str, root: Path | None, path: Path, streets: bool,
          skip: frozenset = frozenset()) -> list[Violation]:
    found: dict[str, list[str]] = {}
    for s in _strings(doc, skip):
        for kind, hit in find_hits(s):
            found.setdefault(kind, []).append(hit)
    if streets:
        for s in _authorities(doc):
            for kind, hit in find_street_hits(s):
                found.setdefault(kind, []).append(hit)
    out = []
    for kind, hits in found.items():
        idx = text.find(hits[0])
        out.append(Violation(RULE, name, line_of(text, max(idx, 0)),
                             f"{len(hits)} {kind}(es) in published data, e.g. {hits[0]!r}; strip at the producer"))
    return out


def check(root: Path, ledger_path: Path | None = None) -> list[Violation]:
    out: list[Violation] = []
    data = root / "harvest" / "public" / "data"
    if data.is_dir():
        for f in sorted(data.glob("*.json")):
            try:
                text = f.read_text(encoding="utf-8")
                doc = json.loads(text)
            except (OSError, ValueError) as e:
                out.append(unreadable(RULE, rel(f, root), e))
                continue
            out += _scan(doc, text, rel(f, root), root, f, streets=False)
        for f in sorted(data.glob("*.json.gz")):
            try:
                text = gzip.decompress(f.read_bytes()).decode("utf-8")
                doc = json.loads(text)
            except (OSError, ValueError) as e:
                out.append(unreadable(RULE, rel(f, root), e))
                continue
            out += _scan(doc, text, rel(f, root), root, f, streets=True)
    if ledger_path is not None and ledger_path.is_file():
        try:
            text = ledger_path.read_text(encoding="utf-8")
            doc = json.loads(text)
        except (OSError, ValueError) as e:
            out.append(unreadable(RULE, str(ledger_path), e))
        else:
            out += _scan(doc, text, str(ledger_path), root, ledger_path, streets=False, skip=_ID_KEYS)
    return out
