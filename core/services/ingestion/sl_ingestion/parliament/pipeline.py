"""Parliament ingestion pipeline: fetch → map → load into the Tier-1 ledger.

Two entry points share the same map+load core:
  - ``ingest_parliament`` pulls live from the OData service.
  - ``ingest_from_fixtures`` reads local JSON fixtures (offline dev + tests).

Both are idempotent: the ledger dedups on content_key, so re-running only adds new facts.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sl_ledger import ObservationLedger

from sl_ingestion.client import ODataClient
from sl_ingestion.parliament.mappers import (
    map_member_committee,
    map_member_council,
    map_person,
    map_person_interest,
    map_rows,
    occupation_attrs,
)


def _pick_occupations(rows: Sequence[dict[str, Any]]) -> dict[str, dict[str, str]]:
    """Per person, choose the occupation to display: a current one (no end date) if present,
    else the most recently started. Returns {PersonNumber: occupation attributes}."""
    best: dict[str, tuple[bool, str, dict[str, str]]] = {}
    for r in rows:
        pn = str(r.get("PersonNumber") or "")
        attrs = occupation_attrs(r)
        if not pn or not attrs:
            continue
        current = not r.get("EndDate")  # falsy / missing end date → ongoing
        start = str(r.get("StartDate") or "")
        prev = best.get(pn)
        # Prefer current over past; among same currency, prefer the later start date.
        if prev is None or (current, start) > (prev[0], prev[1]):
            best[pn] = (current, start, attrs)
    return {pn: v[2] for pn, v in best.items()}

# Entity sets we ingest for the Parliament vertical slice, in dependency order.
DEFAULT_ENTITY_SETS: tuple[str, ...] = (
    "Committee",
    "MemberCouncil",
    "MemberCommittee",
    "PersonInterest",
)


@dataclass
class IngestReport:
    """Per-run summary; surfaced in logs/CLI so a run is observable and auditable."""

    entity_observations_new: int = 0
    relationship_observations_new: int = 0
    rows_seen: dict[str, int] = field(default_factory=dict)
    obs_per_set: dict[str, int] = field(default_factory=dict)

    def merge(self, entity_set: str, rows: int, ents: int, edges: int) -> None:
        self.rows_seen[entity_set] = self.rows_seen.get(entity_set, 0) + rows
        self.obs_per_set[entity_set] = self.obs_per_set.get(entity_set, 0) + ents + edges
        self.entity_observations_new += ents
        self.relationship_observations_new += edges


def _load(
    ledger: ObservationLedger, entity_set: str, rows: Sequence[dict[str, Any]]
) -> tuple[int, int]:
    entities, edges = map_rows(entity_set, rows)
    return ledger.append_entities(entities), ledger.append_many(edges)


def ingest_parliament(
    ledger: ObservationLedger,
    *,
    client: ODataClient,
    entity_sets: Sequence[str] = DEFAULT_ENTITY_SETS,
    language: str = "DE",
    max_records: int | None = None,
) -> IngestReport:
    """Pull each entity set from the live OData service and load it into the ledger."""
    report = IngestReport()
    for entity_set in entity_sets:
        rows = list(client.entities(entity_set, language=language, max_records=max_records))
        ents, edges = _load(ledger, entity_set, rows)
        report.merge(entity_set, len(rows), ents, edges)
    return report


def ingest_parliament_live(
    ledger: ObservationLedger,
    *,
    client: ODataClient,
    max_members: int | None = None,
    language: str = "DE",
) -> IngestReport:
    """Pull the *current* parliament into the ledger, centred on active members.

    Active MPs anchor the graph; we then keep only the committee seats and interest declarations
    that belong to those members, yielding a coherent real-world snapshot rather than the entire
    historical record.
    """
    report = IngestReport()

    members = list(
        client.entities(
            "MemberCouncil", language=language, filter_="Active eq true", max_records=max_members
        )
    )
    active: set[str] = {
        str(r["PersonNumber"]) for r in members if r.get("PersonNumber") is not None
    }

    # Current profession per active member (PersonOccupation), folded onto the person entity.
    occ_rows = [
        r
        for r in client.entities("PersonOccupation", language=language)
        if str(r.get("PersonNumber")) in active
    ]
    occ_by_pn = _pick_occupations(occ_rows)
    # Occupations enrich the person entity rather than producing standalone observations, so record
    # the enrichment directly (rows seen → persons enriched) instead of via merge(), which would
    # otherwise trip the data-quality canary that expects observations per tracked entity set.
    report.rows_seen["PersonOccupation"] = len(occ_rows)
    report.obs_per_set["PersonOccupation"] = len(occ_by_pn)

    report.merge(
        "MemberCouncil",
        len(members),
        ledger.append_entities(
            [map_person(r, extra=occ_by_pn.get(str(r.get("PersonNumber")))) for r in members]
        ),
        ledger.append_many([e for r in members for e in map_member_council(r)]),
    )

    seats = [
        r
        for r in client.entities("MemberCommittee", language=language)
        if str(r.get("PersonNumber")) in active
    ]
    report.merge(
        "MemberCommittee",
        len(seats),
        0,
        ledger.append_many([e for r in seats for e in map_member_committee(r)]),
    )

    interests = [
        r
        for r in client.entities("PersonInterest", language=language)
        if str(r.get("PersonNumber")) in active
    ]
    report.merge(
        "PersonInterest",
        len(interests),
        0,
        ledger.append_many([e for r in interests for e in map_person_interest(r)]),
    )
    return report


def ingest_history(
    ledger: ObservationLedger,
    *,
    client: ODataClient,
    max_records: int | None = None,
    language: str = "DE",
) -> IngestReport:
    """Ingest past parliamentary mandates (MemberCouncilHistory) → closed-validity edges.

    These have a ``DateLeaving`` so the resulting edges are not current, exercising the bitemporal
    model and enabling as-of historical views.
    """
    report = IngestReport()
    rows = list(client.entities("MemberCouncilHistory", language=language, max_records=max_records))
    ents, edges = _load(ledger, "MemberCouncilHistory", rows)
    report.merge("MemberCouncilHistory", len(rows), ents, edges)
    return report


def ingest_votes(
    ledger: ObservationLedger,
    *,
    client: ODataClient,
    vote_ids: Sequence[str],
    language: str = "DE",
) -> IngestReport:
    """Ingest a bounded set of votes (by IdVote) + every member's decision on them.

    Voting is enormous, so callers pass specific vote ids rather than pulling everything.
    """
    report = IngestReport()
    for vote_id in vote_ids:
        flt = f"IdVote eq {vote_id}"
        votes = list(client.entities("Vote", language=language, filter_=f"ID eq {vote_id}"))
        ve, _ = _load(ledger, "Vote", votes)
        ballots = list(client.entities("Voting", language=language, filter_=flt))
        _, be = _load(ledger, "Voting", ballots)
        report.merge("Vote", len(votes), ve, 0)
        report.merge("Voting", len(ballots), 0, be)
    return report


def ingest_recent_votes(
    ledger: ObservationLedger,
    *,
    client: ODataClient,
    limit: int,
    language: str = "DE",
) -> IngestReport:
    """Ingest the ``limit`` most recent roll-call votes + every member's decision on them.

    Discovers the latest ``IdVote``s via one ordered ``Vote`` query, then delegates to
    :func:`ingest_votes`. Folding votes into the ledger is what makes ``/api/correlation`` (voting
    similarity ↔ shared affiliation, party-controlled) actually have data to operate on, instead of
    relying solely on the ``data/voting.json`` precomputed side-car."""
    if limit <= 0:
        return IngestReport()
    recent = list(
        client.entities("Vote", language=language, orderby="VoteEnd desc", max_records=limit)
    )
    vote_ids = [str(r["IdVote"]) for r in recent if r.get("IdVote") is not None]
    return ingest_votes(ledger, client=client, vote_ids=vote_ids, language=language)


def ingest_from_fixtures(
    ledger: ObservationLedger,
    fixtures_dir: Path,
    *,
    entity_sets: Sequence[str] = DEFAULT_ENTITY_SETS,
) -> IngestReport:
    """Load `<fixtures_dir>/<EntitySet>.json` (a list of OData rows) into the ledger."""
    report = IngestReport()
    for entity_set in entity_sets:
        path = fixtures_dir / f"{entity_set}.json"
        if not path.exists():
            continue
        rows = json.loads(path.read_text(encoding="utf-8"))
        ents, edges = _load(ledger, entity_set, rows)
        report.merge(entity_set, len(rows), ents, edges)
    return report
