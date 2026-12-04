"""Repository hygiene checks from the hardening checklist (reports: vibe-coded software).

- No invisible or bidirectional control characters in code, workflows and agent instruction files: they
  can hide instructions from a human reviewer ("rules file backdoor", Trojan Source).
- The data package lists only files that exist, with the row counts they really have.
"""

from __future__ import annotations

import gzip
import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HIDDEN = {chr(c) for c in [*range(0x202A, 0x202F), *range(0x2066, 0x206A), *range(0x200B, 0x2010), 0x2060, 0xFEFF]}
CODE = (".py", ".mjs", ".js", ".sh", ".yml", ".yaml", ".toml", ".cfg")


def _tracked() -> list[Path]:
    out = subprocess.run(["git", "-C", str(REPO), "ls-files"], capture_output=True, text=True, check=True).stdout
    return [REPO / p for p in out.splitlines()]


def test_no_hidden_or_bidi_characters_in_code_and_agent_instructions():
    bad = []
    for p in _tracked():
        rel = p.relative_to(REPO).as_posix()
        agent_file = p.name in {"CLAUDE.md", "AGENTS.md", ".cursorrules"} or rel.startswith(".github/")
        if not (p.suffix in CODE or agent_file) or not p.is_file():
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        hits = {f"U+{ord(ch):04X}" for ch in text if ch in HIDDEN}
        if hits:
            bad.append(f"{rel}: {sorted(hits)}")
    assert not bad, "invisible/bidi characters:\n" + "\n".join(bad)


def _rows(path: Path) -> int | None:
    if path.suffix == ".json":
        doc = json.loads(path.read_text(encoding="utf-8"))
        return len(doc) if isinstance(doc, list) else None
    return None


def test_data_package_resources_exist_with_their_row_counts():
    data = REPO / "harvest/public/data"
    pkg = json.loads((data / "datapackage.json").read_text(encoding="utf-8"))
    missing, wrong = [], []
    for r in pkg["resources"]:
        f = data / r["path"]
        if not f.is_file():
            missing.append(r["path"])
            continue
        if f.name.endswith(".gz"):
            gzip.decompress(f.read_bytes())  # readable
            continue
        n = _rows(f)
        if n is not None and isinstance(r.get("rowCount"), int) and n != r["rowCount"]:
            wrong.append(f'{r["path"]}: rowCount {r["rowCount"]}, file has {n}')
    assert not missing, f"listed but missing: {missing}"
    assert not wrong, "\n".join(wrong)
