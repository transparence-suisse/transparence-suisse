"""Check the shipped harvest files against their table schemas (`schemas.json`, Frictionless Table Schema).

    python -m st_release.schema_check [--root .] [--schemas release/st_release/schemas.json]

A refresh can go wrong without any count changing much: a field disappears or is renamed, a required value
turns null, a date comes back in another format, a key is duplicated, or a new field appears. Each of those
fails here. Fields are closed: a field the schema does not list is an error, so new data (possibly about
persons) cannot reach a release without a person adding it to the schema first.

Supported: field types string, integer, number, boolean, date (ISO calendar date), array, object, any;
constraints required, unique, minimum, maximum, pattern, enum; primaryKey; for files whose records sit in
an object, `records` (the key of the array) and `required_top_level`. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCHEMAS = HERE / "schemas.json"
EXAMPLES = 3


def _type_ok(t: str, v) -> bool:
    if t == "any":
        return True
    if t == "string":
        return isinstance(v, str)
    if t == "integer":
        return isinstance(v, int) and not isinstance(v, bool)
    if t == "number":
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    if t == "boolean":
        return isinstance(v, bool)
    if t == "array":
        return isinstance(v, list)
    if t == "object":
        return isinstance(v, dict)
    if t == "date":
        if not isinstance(v, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
            return False
        try:
            date.fromisoformat(v)
        except ValueError:
            return False
        return True
    raise ValueError(f"unsupported field type {t!r}")


def check_records(name: str, rows, schema: dict) -> list[str]:
    """Problems of one resource, grouped: '<name>: <field>: <problem> (<n> rows, e.g. rows [..])'."""
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        return [f"{name}: records are not a list of objects"]
    fields = {f["name"]: f for f in schema["fields"]}
    found: dict[tuple[str, str], list[int]] = defaultdict(list)

    def bad(field: str, problem: str, i: int) -> None:
        found[(field, problem)].append(i)

    seen: dict[str, Counter] = {f: Counter() for f, d in fields.items() if d.get("constraints", {}).get("unique")}
    pk = schema.get("primaryKey") or []
    pk_seen: Counter = Counter()
    for i, r in enumerate(rows):
        for k in r:
            if k not in fields:
                bad(k, "field not in the schema", i)
        for f, d in fields.items():
            c = d.get("constraints", {})
            if f not in r or r[f] is None:
                if c.get("required"):
                    bad(f, "required value missing or null", i)
                continue
            v = r[f]
            if not _type_ok(d["type"], v):
                bad(f, f"not of type {d['type']}", i)
                continue
            if "minimum" in c and v < c["minimum"]:
                bad(f, f"below minimum {c['minimum']}", i)
            if "maximum" in c and v > c["maximum"]:
                bad(f, f"above maximum {c['maximum']}", i)
            if "pattern" in c and not re.fullmatch(c["pattern"], v):
                bad(f, f"does not match {c['pattern']}", i)
            if "enum" in c and v not in c["enum"]:
                bad(f, "value not in enum", i)
            if f in seen:
                seen[f][json.dumps(v, sort_keys=True)] += 1
        if pk:
            pk_seen[json.dumps([r.get(k) for k in pk])] += 1
    out = []
    for (f, problem), idx in sorted(found.items()):
        out.append(f"{name}: {f}: {problem} ({len(idx)} rows, e.g. rows {idx[:EXAMPLES]})")
    for f, cnt in seen.items():
        dups = sum(n - 1 for n in cnt.values() if n > 1)
        if dups:
            out.append(f"{name}: {f}: {dups} duplicate values in a unique field")
    dups = sum(n - 1 for n in pk_seen.values() if n > 1)
    if dups:
        out.append(f"{name}: primaryKey {pk}: {dups} duplicates")
    return out


def check_resource(res: dict, root: Path) -> list[str]:
    name = res["name"]
    path = root / res["path"]
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [f"{name}: cannot be read or parsed: {type(e).__name__}: {e}"]
    if "records" in res:
        if not isinstance(doc, dict):
            return [f"{name}: expected an object with the records under {res['records']!r}"]
        out = [f"{name}: top-level key {k!r} missing" for k in res.get("required_top_level", []) if k not in doc]
        if res["records"] not in doc:
            return out + [f"{name}: records key {res['records']!r} missing"]
        return out + check_records(name, doc[res["records"]], res["schema"])
    return check_records(name, doc, res["schema"])


def load(path: Path = SCHEMAS) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["resources"]


def check(root: Path, schemas: Path = SCHEMAS) -> list[str]:
    out: list[str] = []
    for res in load(schemas):
        out += check_resource(res, root)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--schemas", type=Path, default=SCHEMAS)
    a = ap.parse_args(argv)
    problems = check(a.root, a.schemas)
    for p in problems:
        print(p)
    n = len(load(a.schemas))
    print(f"schema check: {n} files, {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
