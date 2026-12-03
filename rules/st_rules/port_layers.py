"""Regenerate st_rules/layers.json from harvest/scripts/lib/layers.mjs.

The .mjs file is the source of truth; this evaluates it with node (no JS parsing in
Python) and freezes LAYERS, RETIREMENTS, LEAD_CONTRACT and VERDICT_WORDS as JSON.

    python -m st_rules.port_layers [--root PATH]
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from st_rules.common import find_root

_JS = """
const m = await import(process.argv[1]);
process.stdout.write(JSON.stringify({
  layers: m.LAYERS, retirements: m.RETIREMENTS,
  lead_contract: m.LEAD_CONTRACT, verdict_words: m.VERDICT_WORDS,
}));
"""


def port(root: Path) -> dict:
    src = root / "harvest/scripts/lib/layers.mjs"
    out = subprocess.run(
        ["node", "--input-type=module", "-e", _JS, src.as_uri()],
        check=True, capture_output=True, text=True,
    ).stdout
    return {"_generated_from": "harvest/scripts/lib/layers.mjs", **json.loads(out)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path)
    args = ap.parse_args(argv)
    root = args.root or find_root()
    data = port(root)
    dest = Path(__file__).with_name("layers.json")
    dest.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {dest} ({len(data['layers'])} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
