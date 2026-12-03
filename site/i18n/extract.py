"""List the French content strings that are missing or stale, so translations can be refreshed after data changes.

    PYTHONPATH=release:rules:measures python site/i18n/extract.py [--bundle DIR] [--json OUT] [--merge]

Builds the site into a temporary folder (no output is kept), collects every content string that a French page
asks for, and compares it with site/i18n/fr.json.

  --lang L   fr (default) or de: the target language (de translates the English release texts)
  (default)  print a coverage line and every missing / stale string with its key
  --json F   write the missing and stale strings as {key: {"src": ..., "<lang>": ""}} to F (to be translated)
  --merge    add the missing strings to <lang>.json with an empty translation (build treats empty as missing) and
             drop entries whose source no longer occurs

Exit status 0 when nothing is missing, 1 otherwise.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import build as sb  # noqa: E402


def collect(bundle: Path, lang: str = "fr") -> tuple[dict[str, str], dict[str, str], dict[str, dict]]:
    """(missing, stale, seen) where missing/stale map key -> source string. `lang` is the target language:
    fr (German and English sources) or de (English sources of the release documents and measure texts)."""
    f = HERE / f"{lang}.json"
    table = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    b = sb.Bundle(bundle)
    site = sb.Site(b, sb.I18n(HERE / "fr.json", b.forbidden_fr), sb.I18n(HERE / "de.json", lang="de"))
    site.build_all()
    tr = site.i18n if lang == "fr" else site.i18n_de
    missing: dict[str, str] = {}
    stale: dict[str, str] = {}
    for src, ok in tr.seen.items():
        if ok:
            continue
        k = sb.tkey(src)
        ent = table.get(k)
        (stale if ent and ent.get("src") != src else missing)[k] = src
    return missing, stale, tr.seen


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bundle", type=Path, default=None)
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--merge", action="store_true")
    ap.add_argument("--lang", choices=("fr", "de"), default="fr")
    a = ap.parse_args(argv)
    bundle = a.bundle or sb.find_bundle(sb.REPO / "build/release")
    if bundle is None:
        raise SystemExit("no release bundle (see site/README.md)")
    missing, stale, seen = collect(bundle.resolve(), a.lang)
    todo = {**missing, **stale}
    print(f"{a.lang}: {len(seen) - len(todo)} / {len(seen)} content strings translated; "
          f"{len(missing)} missing, {len(stale)} stale")
    if a.json:
        a.json.write_text(json.dumps({k: {"src": s, a.lang: ""} for k, s in todo.items()},
                                     ensure_ascii=False, indent=1), encoding="utf-8")
    elif not a.merge:
        for k, s in todo.items():
            print(f"{k}\t{'STALE' if k in stale else 'MISSING'}\t{s}")
    if a.merge:
        path = HERE / f"{a.lang}.json"
        table = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        keep = {sb.tkey(s) for s in seen}
        table = {k: v for k, v in table.items() if k in keep and k not in stale}
        for k, s in todo.items():
            table[k] = {"src": s, a.lang: ""}
        path.write_text(json.dumps(dict(sorted(table.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"fr.json updated: {len(table)} entries")
    return 1 if todo else 0


if __name__ == "__main__":
    raise SystemExit(main())
