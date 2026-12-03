"""Wire test for ``ingest_recent_votes``: ordered Vote pull → Voting ballots → ledger edges.

Uses a fake OData "client" returning canned rows so we exercise the live path end-to-end without
hitting the network. Catches the audit's "votes never reach the canonical graph" regression:
the snapshot the API serves must contain VOTED_FOR / VOTED_AGAINST edges when ``--votes N`` is used.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from sl_ingestion.parliament import ingest_recent_votes
from sl_ledger import InMemoryLedger
from sl_schema import Predicate


class _FakeClient:
    """Minimal stand-in for ``ODataClient`` that records the params it was called with."""

    def __init__(self, *, votes: list[dict[str, Any]], ballots: dict[str, list[dict[str, Any]]]):
        self._votes = votes
        self._ballots = ballots
        self.orderby_seen: list[str | None] = []
        self.filter_seen: list[str | None] = []

    def entities(
        self,
        entity_set: str,
        *,
        language: str = "DE",
        filter_: str | None = None,
        select: str | None = None,
        orderby: str | None = None,
        max_records: int | None = None,
    ) -> Iterator[dict[str, Any]]:
        self.orderby_seen.append(orderby)
        self.filter_seen.append(filter_)
        if entity_set == "Vote":
            # The wrapper that picks recent ids uses orderby; per-vote enrichment uses filter_.
            if orderby:
                rows = self._votes[:max_records] if max_records else self._votes
            else:
                # filter_ is "ID eq <vote_id>" — slice by that id.
                vid = (filter_ or "").rsplit(" ", 1)[-1]
                rows = [v for v in self._votes if str(v.get("IdVote")) == vid]
            yield from rows
        elif entity_set == "Voting":
            # filter_ is "IdVote eq <id>" — return ballots for that id.
            vid = (filter_ or "").rsplit(" ", 1)[-1]
            yield from self._ballots.get(vid, [])


def test_ingest_recent_votes_pulls_ordered_window_and_writes_edges() -> None:
    end1 = "2026-03-15"
    end2 = "2026-03-14"
    votes = [
        {"IdVote": "9001", "Subject": "A", "VoteEnd": end1},
        {"IdVote": "9002", "Subject": "B", "VoteEnd": end2},
    ]
    ballots = {
        "9001": [
            {"PersonNumber": "100", "IdVote": "9001", "DecisionText": "Ja", "VoteEnd": end1},
            {"PersonNumber": "101", "IdVote": "9001", "DecisionText": "Nein", "VoteEnd": end1},
        ],
        "9002": [
            {"PersonNumber": "100", "IdVote": "9002", "DecisionText": "Ja", "VoteEnd": end2},
        ],
    }
    fake = _FakeClient(votes=votes, ballots=ballots)
    ledger = InMemoryLedger()

    report = ingest_recent_votes(ledger, client=fake, limit=2)

    # Two votes, three ballots → 2 entity observations + 3 relationship observations.
    assert report.rows_seen.get("Vote", 0) == 2
    assert report.rows_seen.get("Voting", 0) == 3

    vote_preds = (Predicate.VOTED_FOR, Predicate.VOTED_AGAINST)
    edges = [o for o in ledger.iter_all() if o.predicate in vote_preds]
    assert len(edges) == 3
    preds = {o.predicate for o in edges}
    assert Predicate.VOTED_FOR in preds and Predicate.VOTED_AGAINST in preds

    # The recent-window query MUST order by VoteEnd descending — otherwise "most recent N" is wrong.
    assert "VoteEnd desc" in (fake.orderby_seen[0] or "")


def test_ingest_recent_votes_zero_limit_is_noop() -> None:
    """``--votes 0`` (the default) must not perform any network work or add observations."""
    fake = _FakeClient(votes=[], ballots={})
    ledger = InMemoryLedger()
    report = ingest_recent_votes(ledger, client=fake, limit=0)
    assert ledger.count() == 0
    assert ledger.count_entities() == 0
    assert report.rows_seen == {} and fake.orderby_seen == []
