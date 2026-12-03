"""Document references: the verifiable pointer back to the exact bytes a fact came from.

Every observation references a ``DocumentRef``. The SHA-256 content hash lets us prove the
source content has not changed since extraction (and detect when it has, triggering
re-ingestion). ``snapshot_uri`` points at an archived copy so a fact remains checkable even
if the live source mutates or disappears.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field


def sha256_hex(content: bytes) -> str:
    """Stable content hash used throughout the provenance system."""
    return hashlib.sha256(content).hexdigest()


class DocumentRef(BaseModel):
    """A pointer to a retrieved source document or API response."""

    model_config = ConfigDict(frozen=True)

    source_id: str
    uri: str
    retrieved_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    content_sha256: str | None = None
    media_type: str | None = None
    # Where an archived copy of the bytes lives (object store / WARC / file).
    snapshot_uri: str | None = None
    # Stable identifier within the source (OData entity key, SOGC publication id, …).
    source_record_id: str | None = None

    @classmethod
    def from_content(
        cls,
        *,
        source_id: str,
        uri: str,
        content: bytes,
        media_type: str | None = None,
        source_record_id: str | None = None,
        snapshot_uri: str | None = None,
    ) -> DocumentRef:
        """Build a reference and compute the content hash in one step."""
        return cls(
            source_id=source_id,
            uri=uri,
            content_sha256=sha256_hex(content),
            media_type=media_type,
            source_record_id=source_record_id,
            snapshot_uri=snapshot_uri,
        )

    def matches(self, content: bytes) -> bool:
        """Whether ``content`` still hashes to the recorded value (tamper/change check)."""
        return self.content_sha256 is not None and self.content_sha256 == sha256_hex(content)
