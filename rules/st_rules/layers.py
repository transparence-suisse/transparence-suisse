"""Rule `layers`: every published data file is classified; retired files are not published.

Classification table: st_rules/layers.json, generated from harvest/scripts/lib/layers.mjs by
st_rules/port_layers.py. v2 semantics (findings.test.mjs 'two-system boundary' and
'retirement is a third state'): every published file is a record or a lead; a retired file
leaves public/data (it lives in harvest/retired/ instead).

datapackage.json describes the package itself and is the one unclassified file (v2 does
the same: layerOf('datapackage.json') is only consulted for declared resources).
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from st_rules.common import Violation, rel

RULE = "layers"
SELF_DESCRIBING = {"datapackage.json"}


def load_layers() -> dict:
    return json.loads(Path(__file__).with_name("layers.json").read_text(encoding="utf-8"))


def check(root: Path, table: dict | None = None) -> list[Violation]:
    table = table or load_layers()
    layers: dict[str, str] = table["layers"]
    data = root / "harvest/public/data"
    out: list[Violation] = []
    if not data.is_dir():
        return [Violation(RULE, rel(data, root), 0, "harvest/public/data not found")]
    for p in sorted(data.iterdir()):
        if not p.is_file() or p.name in SELF_DESCRIBING:
            continue
        layer = layers.get(p.name)
        if layer is None:
            out.append(Violation(RULE, rel(p, root), 0,
                                 "file is not classified in layers.mjs (record/lead/retired)"))
        elif layer == "retired":
            out.append(Violation(RULE, rel(p, root), 0,
                                 "retired file is still in harvest/public/data "
                                 "(must live in harvest/retired/)"))
    out.extend(tracked_leads(root, layers))
    return out


def tracked_files(root: Path) -> list[str] | None:
    try:
        res = subprocess.run(["git", "-C", str(root), "ls-files", "harvest/public/data"],
                             capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None  # not a git checkout (e.g. an archive): nothing to check
    return res.stdout.split()


def tracked_leads(root: Path, layers: dict[str, str], tracked: list[str] | None = None) -> list[Violation]:
    """Lead and retired files stay local: they must not be tracked, so the public
    source repository (built from HEAD) never carries them."""
    tracked = tracked_files(root) if tracked is None else tracked
    out: list[Violation] = []
    for path in tracked or []:
        layer = layers.get(Path(path).name)
        if layer in ("lead", "retired"):
            out.append(Violation(RULE, path, 0,
                                 f"{layer} file is tracked in git; leads and retired files "
                                 "never leave the local machine (add it to .gitignore)"))
    return out
