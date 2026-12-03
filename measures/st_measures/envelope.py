"""The measurement envelope: one schema for every published measurement.

Derived from Lobbyrinth v2's de-facto record schema (`evidence-layer/<name>@1` with
question / coverage / caveats / sources / reproducibility / ethics) plus the merged tool's
rule 5: every base rate names the claim it tests or refutes.

A measurement describes STRUCTURE (organisations, public bodies, procedures). It never
scores or ranks natural persons (ADR-0008). Public bodies (awarding units, offices) and
organisations may be named; persons only on facts two registers state outright (ADR-0013),
which measurements normally do not need at all.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = REPO_ROOT / "build" / "measures"

VERDICT_WORDS = (
    "corrupt", "korrupt", "suspicious", "verdächtig", "capture", "captured", "rigged",
    "illegal", "scandal", "skandal", "conflict of interest", "interessenkonflikt",
)


@dataclass
class ClaimTested:
    """Rule 5: the claim this measurement tests, verbatim, with where it was made."""

    claim: str  # the inference being tested, stated plainly
    source: str  # where it was made: retraction ledger id, article URL, report, or "hypothesis"
    verdict: str  # "supported" | "not supported" | "inconclusive" — about the CLAIM, never a person
    why: str  # the exact inferential step the numbers support or break


@dataclass
class Measurement:
    name: str  # file stem, e.g. "procurement_direct_awards"
    question: str
    method: str
    coverage: dict[str, Any]
    results: dict[str, Any]
    base_rate: dict[str, Any]  # the reference distribution the results are read against
    claims_tested: list[ClaimTested]
    caveats: list[str]
    sources: list[str]  # source ids from sl_provenance.sources.SOURCES
    reproducibility: str  # exact command
    ethics: str = (
        "Structural measurement of public bodies and organisations. No natural person is "
        "scored or ranked."
    )
    schema: str = field(default="")
    generated_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat(timespec="seconds"))

    def __post_init__(self) -> None:
        if not self.schema:
            self.schema = f"measure/{self.name}@1"

    def validate(self) -> None:
        if not self.claims_tested:
            raise ValueError(f"{self.name}: rule 5 — a measurement must name the claim it tests")
        if not self.base_rate:
            raise ValueError(f"{self.name}: a measurement needs a base rate / reference")
        if not self.caveats:
            raise ValueError(f"{self.name}: caveats must not be empty")
        from sl_provenance.sources import SOURCES

        unknown = [s for s in self.sources if s not in SOURCES]
        if unknown:
            raise ValueError(f"{self.name}: unknown source ids {unknown}")
        prose = " ".join([self.question, self.method, *self.caveats,
                          *(c.why for c in self.claims_tested)]).lower()
        hits = [w for w in VERDICT_WORDS if w in prose]
        if hits:
            raise ValueError(f"{self.name}: verdict words in prose {hits}; describe structure")

    def write(self, out_dir: Path = OUT_DIR) -> Path:
        self.validate()
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"{self.name}.json"
        path.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=1), encoding="utf-8")
        return path
