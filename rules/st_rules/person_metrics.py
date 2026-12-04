"""Rule `no-person-metrics` (rule 1, ADR-0008, WP28): no per-person aggregate in shipped data.

`no-person-ranking` looks for ranking vocabulary (score, rank, influence, risk ...) on person
records. This rule closes the gap the WP28 audit found: descriptive-looking per-person
aggregates that still hand a reader a league table of named members - voting alignment with
the group, attendance, loyalty, "longest standing" lists.

A key is forbidden on a person record when it matches
    (alignment|attendance|participation|absence|loyalty|score|rank|longest_standing)
(case-insensitive, substring of the key). A person record is one that `person_ranking`
recognises (person identifier, first/last name, name + person context) or a sponsoring
member row (`member` together with `faction` or `party`). The key is flagged even when its
value is null: the field must not exist. Any key starting with `longest_standing`, or named like a leaderboard of persons
(`members_in_the_most_groups`, `top_members`, `leaderboard` ...), is flagged wherever it is,
because a list of that name is a ranking of whoever is in it. A similarity-style key
(`similarity`, `jaccard` ...) in a record that carries two author/member fields (`a_by`/`b_by`,
`member_a`/`member_b`) is a pairwise score between named persons and is flagged as a `person pair`.

WP32 extends the scan to the legacy SwissLobby data (core/data/*.json) and to pairwise person
fields: a record that carries two named persons (`a_name`/`b_name`, `member_a`/`member_b`, ...)
together with a number (an agreement, a count, a strength) is a `person pair`, and a table keyed
by parliament person numbers whose rows carry numbers (per-member authored/co-signed counts) is a
`person table`. Both are flagged wherever they occur in core/data.

Checked: harvest/public/data/*.json and *.json.gz, core/data/*.json. Aggregated per (file, key).
"""

from __future__ import annotations

import gzip
import json
import re
from collections import OrderedDict
from pathlib import Path

from st_rules.common import Violation, line_of, rel, unreadable
from st_rules.person_ranking import person_id_keys

RULE = "no-person-metrics"

FORBIDDEN = re.compile(r"alignment|attendance|participation|absence|loyalty|score|rank|longest_standing", re.I)
# A list named for an extreme (lowest, top, narrowest ...) that holds person records ranks them,
# whatever the field inside is called (longitudinal.json once carried participation "lowest" lists).
_EXTREME = re.compile(r"^(?:lowest|highest|top|bottom|most|least|narrowest|widest|best|worst|first|last)(?:_|$)", re.I)
_LONGEST = re.compile(r"^longest_standing", re.I)
# A list keyed like a leaderboard of persons (WP31: members_in_the_most_groups), wherever it is.
_LEADERBOARD = re.compile(
    r"^(?:members?|persons?|mps?|politicians?|councillors?|parliamentarians?)_(?:in_the_)?(?:most|top|busiest|highest|largest)"
    r"|most_groups|busiest_members?|leaderboard|league_table|top_members|top_persons",
    re.I,
)
# A pairwise score between two named persons (WP31: text_reuse pairs): a similarity-like key
# in a record that also carries two author/member fields.
_PAIR_SCORE = re.compile(r"similarity|jaccard|cosine|overlap_score|match_score", re.I)
_PAIR_PERSON = re.compile(r"^(?:[ab12]_(?:by|author|member|person|mp)|(?:author|member|person|mp|submitter)_?[ab12])$", re.I)


# WP32: two named persons in one record plus a number = a pairwise person field.
_NAMED_PAIR = re.compile(r"^(?:[ab12]_name|(?:member|person|mp|author)_?[ab12]|[ab]_(?:member|person|mp))$", re.I)
_PERSON_NUMBER = re.compile(r"^\d{3,6}$")


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _pair_with_number(rec: dict) -> bool:
    if sum(1 for k in rec if _NAMED_PAIR.match(k)) < 2:
        return False
    return any(_is_number(v) for k, v in rec.items() if not _NAMED_PAIR.match(k))


def _person_table(rec: dict) -> bool:
    """A dict keyed by person numbers whose rows carry numbers (per-member counts)."""
    if len(rec) < 5 or not all(_PERSON_NUMBER.match(str(k)) for k in rec):
        return False
    rows = [v for v in rec.values() if isinstance(v, dict)]
    return len(rows) >= len(rec) // 2 and any(_is_number(x) for r in rows for x in r.values())


def _is_person(rec: dict) -> bool:
    if person_id_keys(rec):
        return True
    keys = {k.strip().lower() for k in rec}
    return "member" in keys and bool(keys & {"faction", "party", "fraktion"})


def find_hits(doc, extended: bool = False) -> "OrderedDict[tuple[str, str], int]":
    """(kind, key) -> count in document order; kind is 'person record', 'ranked list' and, with
    `extended` (core/data), 'person pair' and 'person table'."""
    hits: OrderedDict[tuple[str, str], int] = OrderedDict()

    def add(kind: str, key: str) -> None:
        hits[(kind, key)] = hits.get((kind, key), 0) + 1

    def walk(o) -> None:
        if isinstance(o, dict):
            if extended and _pair_with_number(o):
                for k in o:
                    if _NAMED_PAIR.match(k):
                        add("person pair", k)
            person = _is_person(o)
            for k, v in o.items():
                if extended and isinstance(v, dict) and _person_table(v):
                    add("person table", k)
                if _LONGEST.match(k) or _LEADERBOARD.search(k):
                    add("ranked list", k)
                elif _EXTREME.match(k) and isinstance(v, list) and any(isinstance(x, dict) and _is_person(x) for x in v):
                    add("ranked list", k)
                elif _PAIR_SCORE.search(k) and sum(1 for kk in o if _PAIR_PERSON.match(kk)) >= 2:
                    add("person pair", k)
                elif person and FORBIDDEN.search(k):
                    add("person record", k)
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(doc)
    return hits


def _load(path: Path):
    try:
        raw = path.read_bytes()
        text = (gzip.decompress(raw) if path.name.endswith(".gz") else raw).decode("utf-8")
        return text, json.loads(text)
    except (OSError, ValueError) as e:
        return None, e


def check(root: Path) -> list[Violation]:
    out: list[Violation] = []
    for sub, extended in (("harvest/public/data", False), ("core/data", True)):
        data = root / sub
        if not data.is_dir():
            continue
        for p in sorted(list(data.glob("*.json")) + list(data.glob("*.json.gz"))):
            text, doc = _load(p)
            if text is None:
                out.append(unreadable(RULE, rel(p, root), doc))
                continue
            for (kind, key), n in find_hits(doc, extended).items():
                m = re.search(r'"%s"\s*:' % re.escape(key), text)
                out.append(Violation(
                    RULE, rel(p, root), line_of(text, m.start()) if m else 1,
                    f'{n} {kind}(s) carry the per-person metric key "{key}"; '
                    "remove it at the producer (rule 1: no scoring or ranking of persons)",
                ))
    return out
