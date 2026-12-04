"""Rule `no-person-ranking` (ADR-0008): no record may identify a natural person AND carry a
ranking / score field.

ADR-0008 (harvest/docs/decisions/0008-naming-organisations-not-individuals.md): "no person
is ever ranked or scored (influence, risk, centrality, anomaly count)". v2 enforced it with
a banned-filename list and a banned-field regex (`influence_score|risk_score|...`); this
rule is the structural version - it looks at records, not field spellings.

A *person record* is a JSON object that has either
  * a person-identifier key: person_number / PersonNumber / person_id / politician_id /
    mp_id / member_id / councillor_id / pid / pn, or
  * a first_name/last_name pair, or
  * a `name`-like key together with a person-context key (party, faction, council,
    biography/profile URL, birth date, gender).
`name` + `canton` alone is NOT enough (organisations have those), which keeps organisation
records out.

A *ranking key* is one whose snake/camel-case tokens include score, rank, ranking,
influence, risk, centrality, anomaly (or plurals). It must carry a non-null value, and is
looked for in the record itself and in directly nested objects (not in nested lists, which
are other records and are visited on their own).

Violations are aggregated per (file, identifier key, ranking key) with a count; the line is
that of the first occurrence of the ranking key in the file (approximate for minified JSON).
"""

from __future__ import annotations

import json
import re
from collections import OrderedDict
from pathlib import Path

from st_rules.common import Violation, line_of, rel, unreadable

RULE = "no-person-ranking"

_TOKEN_SPLIT = re.compile(r"[_\-\s]+|(?<=[a-z0-9])(?=[A-Z])")
RANK_TOKENS = {
    "score", "scores", "rank", "ranks", "ranking", "rankings", "influence", "risk",
    "centrality", "anomaly", "anomalies",
}
PERSON_ID_KEYS = {
    "personnumber", "person_number", "person_id", "personid", "politician_id", "politicianid",
    "mp_id", "mpid", "member_id", "memberid", "councillor_id", "councillorid",
    # short forms used by the vote-matrix scripts (longitudinal.json carried "pid"/"pn" rows)
    "pid", "pn",
}
NAME_KEYS = {"name", "full_name", "fullname", "person_name", "politician_name", "mp_name"}
PERSON_CONTEXT_KEYS = {
    "party", "partei", "party_abbr", "faction", "fraction", "fraktion", "council", "rat",
    "profile_url", "biography_url", "birth_date", "birthdate", "date_of_birth", "gender",
    "sex", "first_name", "firstname", "last_name", "lastname",
}


def _norm(k: str) -> str:
    return k.strip().lower()


def ranking_key(key: str) -> bool:
    return any(t.lower() in RANK_TOKENS for t in _TOKEN_SPLIT.split(key) if t)


def person_id_keys(rec: dict) -> list[str]:
    keys = {_norm(k): k for k in rec}
    ids = [keys[k] for k in keys if k in PERSON_ID_KEYS]
    if ids:
        return ids
    if {"first_name", "last_name"} <= keys.keys() or {"firstname", "lastname"} <= keys.keys():
        return [keys.get("first_name") or keys["firstname"]]
    names = [keys[k] for k in keys if k in NAME_KEYS]
    if names and any(k in PERSON_CONTEXT_KEYS for k in keys):
        return names
    return []


def _own_ranking_keys(rec: dict) -> list[str]:
    found = [k for k, v in rec.items() if ranking_key(k) and v is not None]
    for k, v in rec.items():
        if isinstance(v, dict):
            found += [f"{k}.{kk}" for kk, vv in v.items() if ranking_key(kk) and vv is not None]
    return found


def find_hits(doc) -> "OrderedDict[tuple[str, str], int]":
    """(identifier key, ranking key) -> count, in document order."""
    hits: OrderedDict[tuple[str, str], int] = OrderedDict()

    def walk(o) -> None:
        if isinstance(o, dict):
            ids = person_id_keys(o)
            if ids:
                for rk in _own_ranking_keys(o):
                    hits[(ids[0], rk)] = hits.get((ids[0], rk), 0) + 1
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(doc)
    return hits


def check_file(path: Path, root: Path) -> list[Violation]:
    try:
        text = path.read_text(encoding="utf-8")
        doc = json.loads(text)
    except (OSError, ValueError) as e:
        return [unreadable(RULE, rel(path, root), e)]
    out: list[Violation] = []
    for (idk, rk), n in find_hits(doc).items():
        leaf = rk.rsplit(".", 1)[-1]
        m = re.search(r'"%s"\s*:' % re.escape(leaf), text)
        out.append(Violation(
            RULE, rel(path, root), line_of(text, m.start()) if m else 1,
            f'{n} record(s) identify a person ("{idk}") and carry ranking key "{rk}" (ADR-0008)',
        ))
    return out


def check(root: Path) -> list[Violation]:
    data = root / "harvest/public/data"
    out: list[Violation] = []
    for p in sorted(data.glob("*.json")) if data.is_dir() else []:
        out += check_file(p, root)
    return out
