"""Minimaler JSON-Schema-Prüfer für kit/schema (nur stdlib).

Unterstützt genau die Schlüsselwörter, die gemeinde_vergaben.schema.json verwendet:
$ref, type, const, enum, required, properties, additionalProperties, items, minItems, minLength,
minimum, pattern, format=date, allOf, if/then. Wer jsonschema installiert hat, nutzt besser dieses.

    python kit/tools/validate_example.py [datei.json]   # Standard: das Beispiel
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
SCHEMA = json.loads((KIT / "schema" / "gemeinde_vergaben.schema.json").read_text(encoding="utf-8"))

TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}


def is_type(v, t):
    if t == "integer":
        return isinstance(v, int) and not isinstance(v, bool)
    if t == "number":
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    return isinstance(v, TYPES[t])


def resolve(ref):
    node = SCHEMA
    for part in ref.lstrip("#/").split("/"):
        node = node[part]
    return node


def check(v, s, path="$"):
    errs = []
    if "$ref" in s:
        return check(v, resolve(s["$ref"]), path)
    if "type" in s:
        ts = s["type"] if isinstance(s["type"], list) else [s["type"]]
        if not any(is_type(v, t) for t in ts):
            return [f"{path}: Typ {type(v).__name__} nicht in {ts}"]
    if "const" in s and v != s["const"]:
        errs.append(f"{path}: erwartet {s['const']!r}")
    if "enum" in s and v not in s["enum"]:
        errs.append(f"{path}: {v!r} nicht in enum")
    if isinstance(v, str):
        if "minLength" in s and len(v) < s["minLength"]:
            errs.append(f"{path}: zu kurz")
        if "pattern" in s and not re.search(s["pattern"], v):
            errs.append(f"{path}: {v!r} passt nicht auf {s['pattern']}")
        if s.get("format") == "date":
            try:
                date.fromisoformat(v)
            except ValueError:
                errs.append(f"{path}: kein Datum")
    if isinstance(v, (int, float)) and not isinstance(v, bool) and "minimum" in s and v < s["minimum"]:
        errs.append(f"{path}: unter Minimum")
    if isinstance(v, dict):
        for r in s.get("required", []):
            if r not in v:
                errs.append(f"{path}: Pflichtfeld {r} fehlt")
        props = s.get("properties", {})
        for k, val in v.items():
            if k in props:
                errs += check(val, props[k], f"{path}.{k}")
            elif s.get("additionalProperties") is False:
                errs.append(f"{path}: unbekanntes Feld {k}")
    if isinstance(v, list):
        if "minItems" in s and len(v) < s["minItems"]:
            errs.append(f"{path}: zu wenige Elemente")
        if "items" in s:
            for i, x in enumerate(v):
                errs += check(x, s["items"], f"{path}[{i}]")
    for sub in s.get("allOf", []):
        if "if" in sub:
            if not check(v, sub["if"], path):
                errs += check(v, sub["then"], path)
        else:
            errs += check(v, sub, path)
    return errs


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else KIT / "schema" / "gemeinde_vergaben.beispiel.json"
    problems = check(json.loads(target.read_text(encoding="utf-8")), SCHEMA)
    for p in problems:
        print(p)
    print("gültig" if not problems else f"{len(problems)} Fehler")
    sys.exit(1 if problems else 0)
