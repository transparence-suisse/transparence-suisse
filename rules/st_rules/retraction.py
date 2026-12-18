"""Rule `retraction-forbid`: a retracted claim must not reappear in published text.

Source of truth: harvest/scripts/data/retractions.json (never copied here).

Semantics mirror v2 harvest/scripts/findings.test.mjs, describe('a retraction is
permanent (round nine)'):
  * match = case-insensitive substring of any `forbid` string (`text.toLowerCase()
    .not.toContain(pattern.toLowerCase())`);
  * every published page is checked (v2: public/*.html, now retired; here the site/ sources
    and any built site in build/site, see common.published_pages);
  * every published data file public/data/*.json is checked EXCEPT files whose job
    is to record or refute a retraction and therefore must quote it (v2 EXEMPT regex,
    reproduced as DATA_EXEMPT below);
  * the ledger must be well formed (v2 'the ledger is well formed ...').

Extension (not in v2, which only scanned pages and data): README/CLAUDE/docs prose.
Excluded by instruction: docs/merge/** (internal inventories quoting claims to
catalogue them) and harvest/docs/decisions/** (historical ADRs). A prose line may
opt out with the marker `st-rules: quotes-retraction` on the same or the previous
line, for text that quotes a retracted claim in order to refute it.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from st_rules.common import Violation, line_of, published_pages, rel

RULE = "retraction-forbid"
LEDGER = "harvest/scripts/data/retractions.json"

# v2: findings.test.mjs `const EXEMPT = /^(leads|precedent|cantonal_findings|datapackage|
# slate_attribution|refutations)\.json$/` - "A file whose job is to record or refute a
# retraction must quote the claim."
DATA_EXEMPT = re.compile(
    r"^(leads|precedent|cantonal_findings|datapackage|slate_attribution|refutations)\.json$"
)
MARKER = "st-rules: quotes-retraction"
MAX_PER_PATTERN = 3


def load_ledger(root: Path) -> dict:
    return json.loads((root / LEDGER).read_text(encoding="utf-8"))


def ledger_problems(ledger: dict) -> list[str]:
    out: list[str] = []
    entries = ledger.get("retractions") or []
    if len(entries) <= 5:
        out.append("ledger has 5 or fewer entries")
    for r in entries:
        i = r.get("id", "?")
        if not r.get("claimed"):
            out.append(f"{i} has no claim")
        if len(r.get("why_false", "")) <= 40:
            out.append(f"{i} does not say why it was false")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r.get("retracted", "")):
            out.append(f"{i} has no ISO retraction date")
        if not (isinstance(r.get("forbid"), list) and r["forbid"]):
            out.append(f"{i} forbids nothing")
    return out


def _prose_files(root: Path) -> list[Path]:
    files: list[Path] = []

    def add(p: Path) -> None:
        if p.is_file():
            files.append(p)

    add(root / "README.md")
    add(root / "CLAUDE.md")
    docs = root / "docs"
    if docs.is_dir():
        for p in sorted(docs.rglob("*")):
            r = p.relative_to(docs).parts
            if p.is_file() and p.suffix in {".md", ".txt", ".html"} and r[0] != "merge":
                files.append(p)
    harvest = root / "harvest"
    add(harvest / "README.md")
    for p in sorted(harvest.glob("METHODOLOGY*.md")):
        add(p)
    for p in sorted(harvest.glob("*.md")):
        if p not in files:
            files.append(p)
    hdocs = harvest / "docs"
    if hdocs.is_dir():
        for p in sorted(hdocs.rglob("*.md")):
            if p.relative_to(hdocs).parts[0] != "decisions" and p not in files:
                files.append(p)
    return files


def _published_files(root: Path) -> list[tuple[Path, bool]]:
    """(path, apply_data_exemption) for pages and data files."""
    pub = root / "harvest/public"
    out: list[tuple[Path, bool]] = [(p, False) for p in published_pages(root)]
    data = pub / "data"
    if data.is_dir():
        out += [(p, True) for p in sorted(data.glob("*.json"))]
    return out


def _inside_number(low: str, i: int, n: int) -> bool:
    """A forbidden phrase that starts or ends with a digit only matches as whole numbers."""
    before = low[i - 1] if i > 0 else ""
    after = low[i + n] if i + n < len(low) else ""
    return (low[i].isdigit() and before.isdigit()) or (low[i + n - 1].isdigit() and after.isdigit())


def _scan(text: str, patterns: list[tuple[str, str]], honour_marker: bool):
    low = text.lower()
    lines = text.split("\n")
    for pattern, rid in patterns:
        needle = pattern.lower()
        start, n = 0, 0
        while (i := low.find(needle, start)) != -1:
            start = i + len(needle)
            if _inside_number(low, i, len(needle)):
                continue  # "4 of 15" is not retracted inside "104 of 155"
            ln = line_of(text, i)
            if honour_marker and (
                MARKER in lines[ln - 1] or (ln >= 2 and MARKER in lines[ln - 2])
            ):
                continue
            n += 1
            if n <= MAX_PER_PATTERN:
                yield pattern, rid, ln


def check(root: Path) -> list[Violation]:
    ledger = load_ledger(root)
    out = [Violation(RULE, LEDGER, 1, f"malformed ledger: {p}") for p in ledger_problems(ledger)]
    retractions = ledger.get("retractions") or []
    patterns = [(p, r["id"]) for r in retractions for p in r.get("forbid", [])]
    dates = {r["id"]: r.get("retracted", "?") for r in retractions}

    targets = [(p, False, True) for p in _prose_files(root)]
    targets += [(p, exempt, False) for p, exempt in _published_files(root)]
    for path, data_exempt, prose in targets:
        if data_exempt and DATA_EXEMPT.match(path.name):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for pattern, rid, ln in _scan(text, patterns, honour_marker=prose):
            out.append(Violation(
                RULE, rel(path, root), ln,
                f'reintroduces "{pattern}" (retracted {dates[rid]}: {rid})',
            ))
    return out
