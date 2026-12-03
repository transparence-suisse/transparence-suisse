"""Rule `ledger-integrity`: invariants over a ledger snapshot (sl_ledger.snapshot format).

Snapshot JSON: {"version", "entity_observations": [...], "observations": [...]}.
Checks (modelled on the `integrity` check of the glasshouse prototype):
  * source_id of every observation / entity observation is in sl_provenance.sources.SOURCES;
  * document.content_sha256 is present (the verifiable pointer to the exact bytes);
  * each edge passes sl_schema.validate_edge_types(predicate, subject.type, object.type);
  * badge sources (`parl_access_register`, `internet_archive`): the only PERSON allowed is
    the *sponsoring member* in subject position of SPONSORS_ACCESS_FOR. A PERSON entity
    observation, a PERSON object, or a PERSON on any other predicate from these sources
    would mean a pass holder (a private individual) became a node (ADR-0008);
  * a PERSON flagged attributes.pseudonymous == "true" carries nothing but the pseudonym
    label (`individual:<12 hex>`): no source_key/scheme, no other attributes;
  * content keys (Observation.content_key / EntityObservation.content_key) are unique.

Lines in the report are 1-based indexes of the row within its array (JSON snapshots carry
no source lines); the message names the array.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from st_rules.common import Violation

RULE = "ledger-integrity"
PERSON_FORBIDDEN_SOURCES = {"parl_access_register", "internet_archive"}
PSEUDONYM = re.compile(r"^individual:[0-9a-f]{12}$")


def _import_core(root: Path | None):
    """Prefer this checkout's core packages over any installed copy."""
    if root is not None:
        for pkg in sorted((root / "core/packages").glob("*")):
            if (pkg / "pyproject.toml").is_file() and str(pkg) not in sys.path:
                sys.path.insert(0, str(pkg))
    from sl_provenance import EntityObservation, Observation
    from sl_provenance.sources import SOURCES
    from sl_schema import NodeType, Predicate, validate_edge_types
    return EntityObservation, Observation, SOURCES, NodeType, Predicate, validate_edge_types


def check(ledger_path: Path, root: Path | None = None) -> list[Violation]:
    EntityObservation, Observation, SOURCES, NodeType, Predicate, validate_edge_types = (
        _import_core(root)
    )
    name = str(ledger_path)
    payload = json.loads(ledger_path.read_text(encoding="utf-8"))
    out: list[Violation] = []
    seen: dict[tuple[str, str], tuple[str, int]] = {}

    def v(i: int, msg: str, arr: str) -> None:
        out.append(Violation(RULE, name, i, f"{arr}: {msg}"))

    def common(row: dict, i: int, arr: str) -> None:
        sid = row.get("source_id")
        if sid not in SOURCES:
            v(i, f"source_id {sid!r} is not in the source registry", arr)
        if not (row.get("document") or {}).get("content_sha256"):
            v(i, "document.content_sha256 missing", arr)

    def person(node: dict, sid: str | None, i: int, arr: str,
               sponsor_ok: bool = False) -> None:
        if node.get("type") == "PSEUDONYMOUS_DONOR":
            label = node.get("label", "")
            if not PSEUDONYM.match(label) or node.get("source_key"):
                v(i, f"PSEUDONYMOUS_DONOR {label!r} is not a bare pseudonym", arr)
            return
        if node.get("type") != "PERSON":
            return
        label = node.get("label", "")
        if sid in PERSON_FORBIDDEN_SOURCES and not sponsor_ok:
            v(i, f"PERSON node from badge source {sid} is forbidden unless it is the "
                 "sponsoring member (pass holders must never become nodes, ADR-0008)", arr)
        attrs = node.get("attributes") or {}
        if str(attrs.get("pseudonymous", "")).lower() == "true":
            extra = sorted(k for k in attrs if k != "pseudonymous")
            if extra or node.get("source_key") or node.get("source_key_scheme"):
                v(i, f"pseudonymous PERSON {label!r} carries more than the pseudonym "
                     f"(attributes {extra}, source_key {node.get('source_key')!r})", arr)
            if not PSEUDONYM.match(label):
                v(i, f"pseudonymous PERSON label {label!r} is not a pseudonym", arr)

    def unique(model, row: dict, i: int, arr: str) -> None:
        try:
            key = model.model_validate(row).content_key()
        except Exception as e:  # noqa: BLE001 - report any model violation as an integrity break
            v(i, f"row does not validate as {model.__name__}: {str(e).splitlines()[0]}", arr)
            return
        k = (arr, key)
        if k in seen:
            v(i, f"duplicate content key (also row {seen[k][1]})", arr)
        else:
            seen[k] = (arr, i)

    for i, o in enumerate(payload.get("observations", []), 1):
        arr = "observations"
        common(o, i, arr)
        sub, obj = o.get("subject") or {}, o.get("object") or {}
        try:
            validate_edge_types(Predicate(o.get("predicate")), NodeType(sub.get("type")),
                                NodeType(obj.get("type")))
        except ValueError as e:
            v(i, str(e).splitlines()[0], arr)
        person(sub, o.get("source_id"), i, arr,
               sponsor_ok=o.get("predicate") == "SPONSORS_ACCESS_FOR")
        person(obj, o.get("source_id"), i, arr)
        unique(Observation, o, i, arr)

    for i, e in enumerate(payload.get("entity_observations", []), 1):
        arr = "entity_observations"
        common(e, i, arr)
        person(e.get("node") or {}, e.get("source_id"), i, arr)
        unique(EntityObservation, e, i, arr)
    return out
