"""Reusable value types: multilingual strings, bitemporal validity, confidence.

Switzerland has four national languages; entity names and labels routinely differ across
them (e.g. an association's DE vs FR name). ``LangString`` keeps all variants rather than
collapsing to one, which is essential for both display and entity resolution.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

# A probability/confidence in [0, 1]. Used pervasively on observations and edges.
Confidence = Annotated[float, Field(ge=0.0, le=1.0)]


class Lang(StrEnum):
    """Languages we carry. RM = Romansh (4th national language)."""

    DE = "de"
    FR = "fr"
    IT = "it"
    RM = "rm"
    EN = "en"


# Preference order when a requested language is missing.
_FALLBACK_ORDER: tuple[Lang, ...] = (Lang.DE, Lang.FR, Lang.IT, Lang.EN, Lang.RM)


class LangString(BaseModel):
    """A string available in zero or more languages."""

    model_config = ConfigDict(frozen=True)

    values: dict[Lang, str] = Field(default_factory=dict)

    @classmethod
    def of(cls, **kwargs: str) -> LangString:
        """Convenience constructor: ``LangString.of(de="Verein", fr="Association")``."""
        return cls(values={Lang(k): v for k, v in kwargs.items() if v})

    def get(self, lang: Lang) -> str | None:
        return self.values.get(lang)

    def preferred(self, lang: Lang | None = None) -> str | None:
        """Best available value: requested language, then the fallback order."""
        if lang is not None and lang in self.values:
            return self.values[lang]
        for candidate in _FALLBACK_ORDER:
            if candidate in self.values:
                return self.values[candidate]
        return None

    def is_empty(self) -> bool:
        return not self.values


class ValidityPeriod(BaseModel):
    """When a relationship/attribute held in the *real world*. Either bound may be open
    (``None``) for ongoing or unknown-start facts."""

    model_config = ConfigDict(frozen=True)

    valid_from: date | None = None
    valid_to: date | None = None

    @model_validator(mode="after")
    def _check_order(self) -> ValidityPeriod:
        if self.valid_from and self.valid_to and self.valid_from > self.valid_to:
            raise ValueError(f"valid_from {self.valid_from} is after valid_to {self.valid_to}")
        return self

    def is_current(self, on: date | None = None) -> bool:
        ref = on or datetime.now(UTC).date()
        if self.valid_from and ref < self.valid_from:
            return False
        return not (self.valid_to and ref > self.valid_to)

    def overlaps(self, other: ValidityPeriod) -> bool:
        """Whether two periods share any real-world time (open bounds extend to infinity)."""
        if self.valid_to and other.valid_from and self.valid_to < other.valid_from:
            return False
        return not (other.valid_to and self.valid_from and other.valid_to < self.valid_from)


class Bitemporal(BaseModel):
    """Validity time (real world) + transaction time (when we recorded it).

    ``recorded_at`` / ``superseded_at`` let us reconstruct exactly what the graph asserted
    at any past moment — the backbone of reproducible "as-of" queries.
    """

    model_config = ConfigDict(frozen=True)

    validity: ValidityPeriod = Field(default_factory=ValidityPeriod)
    recorded_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    superseded_at: datetime | None = None

    @property
    def is_active_record(self) -> bool:
        """True while this record is the current assertion (not yet superseded)."""
        return self.superseded_at is None
