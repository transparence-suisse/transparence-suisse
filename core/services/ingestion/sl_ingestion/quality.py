"""Data-quality canary: detect source schema drift and ingestion anomalies early.

The motivating failure: a source renames a field (e.g. PersonInterest dropped ``Description`` for
``InterestName``) and the mapper silently produces zero edges. These checks turn that into a loud
error: rows present but no observations produced, missing expected fields, or suspiciously low row
counts. Run after every ingest.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class QualityIssue:
    severity: str  # "error" | "warn"
    entity_set: str
    message: str


@dataclass(frozen=True)
class FieldExpectation:
    """Expectations for one entity set. ``required_any`` is a list of field-groups; each group is
    satisfied if at least one of its alternative names is present (tolerates field renames within
    a known set, but flags total disappearance)."""

    entity_set: str
    required_any: tuple[tuple[str, ...], ...]
    min_rows: int = 1


# Verified against the live ws.parlament.ch schema (2026-05). Alternatives include both the real
# field and any fixture-compat fallback the mappers accept.
PARLIAMENT_EXPECTATIONS: dict[str, FieldExpectation] = {
    "MemberCouncil": FieldExpectation(
        "MemberCouncil",
        required_any=(
            ("PersonNumber",),
            ("LastName", "OfficialName"),
            ("CouncilName",),
            ("PartyName",),
        ),
        min_rows=50,
    ),
    "MemberCommittee": FieldExpectation(
        "MemberCommittee",
        required_any=(("PersonNumber",), ("CommitteeName", "Abbreviation")),
        min_rows=50,
    ),
    "PersonInterest": FieldExpectation(
        "PersonInterest",
        required_any=(("PersonNumber",), ("InterestName", "Description", "Name")),
        min_rows=1,
    ),
}


def check_rows(
    entity_set: str,
    rows: Sequence[dict[str, Any]],
    expectation: FieldExpectation,
    *,
    sample: int = 25,
) -> list[QualityIssue]:
    """Validate a batch of source rows against expectations."""
    issues: list[QualityIssue] = []
    if len(rows) < expectation.min_rows:
        issues.append(
            QualityIssue(
                "error" if not rows else "warn",
                entity_set,
                f"only {len(rows)} rows (expected >= {expectation.min_rows}) — source changed?",
            )
        )
    if not rows:
        return issues
    seen_fields: set[str] = set()
    for row in rows[:sample]:
        seen_fields.update(k for k, v in row.items() if v not in (None, ""))
    for group in expectation.required_any:
        if not any(name in seen_fields for name in group):
            issues.append(
                QualityIssue(
                    "error",
                    entity_set,
                    f"none of {list(group)} present — likely a renamed/removed source field",
                )
            )
    return issues


def check_output(
    entity_set: str, *, rows_seen: int, observations_produced: int
) -> list[QualityIssue]:
    """The headline canary: rows arrived but the mapper produced nothing → schema drift."""
    if rows_seen > 0 and observations_produced == 0:
        return [
            QualityIssue(
                "error",
                entity_set,
                f"{rows_seen} rows ingested but 0 observations produced — mapper/schema mismatch",
            )
        ]
    return []


def has_errors(issues: Sequence[QualityIssue]) -> bool:
    return any(i.severity == "error" for i in issues)
