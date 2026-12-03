"""Snapshot of the numbers the register gaps cite from lead files.

Lead files (layer `lead` in rules/st_rules/layers.json) stay on the machine that produced
them: they are not tracked in git and never ship. Some register gaps cite a count or a
share from them. Those values are extracted here, one scalar per cited path, together with
the sha256 of the source file, so the gaps build offline and from a clean checkout without
the lead files and without any name in them.

Refresh (needs the local lead files):
    python -m st_measures.lead_extracts
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
SNAPSHOT = HERE / "data" / "lead_extracts.json"
REPO_ROOT = HERE.parents[1]
PUBLIC = REPO_ROOT / "harvest" / "public" / "data"
LAYERS = REPO_ROOT / "rules" / "st_rules" / "layers.json"


def key(path: str, agg: str | None) -> str:
    return f"{path}|{agg}" if agg else path


def lead_files() -> set[str]:
    layers = json.loads(LAYERS.read_text(encoding="utf-8"))["layers"]
    return {k for k, v in layers.items() if v == "lead"}


def load() -> dict[str, Any]:
    return json.loads(SNAPSHOT.read_text(encoding="utf-8"))


def lookup(snapshot: dict[str, Any], file: str, path: str, agg: str | None) -> Any:
    try:
        return snapshot["files"][file]["values"][key(path, agg)]
    except KeyError as exc:
        raise KeyError(f"{file}:{key(path, agg)} is not in {SNAPSHOT.name}; "
                       "run python -m st_measures.lead_extracts with the local lead files") from exc


def refresh() -> dict[str, Any]:
    from . import register_gaps as G

    leads = lead_files()
    files: dict[str, Any] = {}
    for gap in G.load_definitions()["gaps"]:
        for e in gap["evidence"]:
            if e["file"] not in leads:
                continue
            src = PUBLIC / e["file"]
            data = json.loads(src.read_text(encoding="utf-8"))
            value = G._aggregate(G.resolve_path(data, e["path"]), e.get("agg"))
            if not isinstance(value, (bool, int, float, str)):
                raise TypeError(f"{e['file']}:{e['path']} is not a scalar; only scalars are snapshotted")
            entry = files.setdefault(e["file"], {
                "sha256": hashlib.sha256(src.read_bytes()).hexdigest(), "values": {}})
            entry["values"][key(e["path"], e.get("agg"))] = value
    snap = {
        "schema": "lead_extracts@1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "note": "Scalars the register gaps cite from local-only lead files; no names. "
                "Refresh with python -m st_measures.lead_extracts.",
        "files": dict(sorted(files.items())),
    }
    SNAPSHOT.write_text(json.dumps(snap, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return snap


if __name__ == "__main__":
    s = refresh()
    print(f"wrote {SNAPSHOT} ({sum(len(f['values']) for f in s['files'].values())} values "
          f"from {len(s['files'])} lead files)")
