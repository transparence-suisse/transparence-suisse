"""Apply a literal replacement to the sources (and translations) of the translation tables and re-key them.

    python site/i18n/rekey.py "archive.simap.ch" "archiv.simap.ch" [--in-translation]

Use it when a source string changes in a way that does not change its translation (a typo, a URL): the
entry keeps its translation instead of going stale. The replacement is applied to `src`; with
--in-translation also to the translated text.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def tkey(src: str) -> str:
    return hashlib.sha256(src.encode("utf-8")).hexdigest()[:16]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--in-translation", action="store_true")
    a = ap.parse_args(argv)
    for lang in ("fr", "de"):
        path = HERE / f"{lang}.json"
        if not path.is_file():
            continue
        table = json.loads(path.read_text(encoding="utf-8"))
        out, n = {}, 0
        for k, ent in table.items():
            if a.old in ent["src"]:
                n += 1
                ent = {**ent, "src": ent["src"].replace(a.old, a.new)}
                if a.in_translation and lang in ent:
                    ent[lang] = ent[lang].replace(a.old, a.new)
                k = tkey(ent["src"])
            out[k] = ent
        path.write_text(json.dumps(dict(sorted(out.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"{lang}: {n} entries rekeyed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
