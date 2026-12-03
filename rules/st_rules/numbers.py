"""Rule `numbers-in-prose` (WARNING only, never fails the build): drift detector.

CLAUDE.md rule 2 says every published number comes from a data file, yet v2 hard-coded numbers
in its README/METHODOLOGY (docs/merge/lobbyrinth_v2.md section 8 lists the drift). This lists
numbers in README.md files that appear in no harvest/public/data JSON file.

A "number" is a token with 3+ digits (thousands separators ' , . and a decimal part allowed)
or a percentage. Matching is textual on a normalised digit string: "1,595" and "1595" both
look for 1595 as a JSON number or as digits inside a string; "51.6%" looks for 51.6 and 0.516.
Years (1900-2100), pure 3-digit article/ADR/ISO tokens like ADR-0008 and "0001"-style
zero-padded ids are ignored. Output is capped at the top 30 by occurrence.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from st_rules.common import Violation, line_of, rel

RULE = "numbers-in-prose"
TOP = 30
_NUM = re.compile(r"(?<![\w.])(\d{1,3}(?:[’'.,]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)\s*(%)?(?![\w])")
_NUM_IN_DATA = re.compile(r"-?\d+(?:\.\d+)?")


def _norm(tok: str) -> str:
    """Canonical digit string: strip thousands separators, unify decimal point."""
    t = tok.replace("’", "").replace("'", "")
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", t):  # thousands groups only
        return re.sub(r"[.,]", "", t)
    return t.replace(",", ".")


def data_numbers(root: Path) -> set[str]:
    """Every numeric literal (and digit run) in the data files prose may cite, normalised:
    harvest/public/data/*.json, curated measure inputs (measures/st_measures/data/*.json) and
    generated measurement envelopes (build/measures/*.json, written by st_measures.cli)."""
    seen: set[str] = set()
    files: list[Path] = []
    for d in ("harvest/public/data", "measures/st_measures/data", "build/measures"):
        data = root / d
        files += sorted(data.glob("*.json")) if data.is_dir() else []
    for p in files:
        text = p.read_text(encoding="utf-8", errors="replace")
        for m in _NUM_IN_DATA.finditer(text):
            s = m.group(0).lstrip("-")
            seen.add(s)
            if "." in s:
                seen.add(s.rstrip("0").rstrip("."))
    return seen


def _candidates(tok: str, pct: bool) -> set[str]:
    n = _norm(tok)
    # Keep the literal token too: "15.464" may be an identifier (Curia Vista business number)
    # that _norm reads as a Swiss thousands separator.
    c = {n, tok.rstrip("%")}
    if "." in n:
        c.add(n.rstrip("0").rstrip("."))
    if pct:  # 51.6% may be stored as 0.516 or 51.6
        try:
            f = float(n)
            for s in (f"{f / 100:.6f}", f"{f / 100:.4f}", f"{f / 100:.3f}", f"{f / 100:.2f}"):
                c.add(s.rstrip("0").rstrip("."))
        except ValueError:
            pass
    return c


def scan_text(text: str, known: set[str]):
    """Yield (display token, line) for numbers in `text` that are in no data file."""
    for m in _NUM.finditer(text):
        tok, pct = m.group(1), bool(m.group(2))
        digits = re.sub(r"\D", "", tok)
        if not pct and len(digits) < 3:
            continue
        if not pct and re.fullmatch(r"(19|20)\d\d", tok):
            continue
        if not pct and tok.startswith("0"):  # ADR-0008, 0001 ids
            continue
        pre = text[max(0, m.start() - 6):m.start()]
        if re.search(r"(ADR|Art\.?|§|v|RFC|ISO)[\s-]*$", pre):
            continue
        if _candidates(tok, pct) & known:
            continue
        yield tok + ("%" if pct else ""), line_of(text, m.start())


def check(root: Path) -> list[Violation]:
    known = data_numbers(root)
    readmes = [p for p in sorted(root.rglob("README.md"))
               if not {"node_modules", ".venv", ".git", ".claude", "build"} & set(p.relative_to(root).parts)]
    found: Counter[tuple[str, str]] = Counter()
    first: dict[tuple[str, str], int] = {}
    for p in readmes:
        text = p.read_text(encoding="utf-8", errors="replace")
        for tok, ln in scan_text(text, known):
            k = (rel(p, root), tok)
            found[k] += 1
            first.setdefault(k, ln)
    return [
        Violation(RULE, f, first[(f, tok)], f"{tok} appears in prose but in no harvest/public/data "
                                           f"file ({n}x)")
        for (f, tok), n in found.most_common(TOP)
    ]
