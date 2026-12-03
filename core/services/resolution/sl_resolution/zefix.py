"""Resolve organisation names to the Swiss commercial-register UID (the gold-standard anchor).

Once an org carries a ``CHE-###.###.###`` UID, duplicate org nodes collapse deterministically and
interlocks become complete — the single biggest org-side accuracy win. Two backends behind one
interface:
  - ``InMemoryZefixIndex`` — offline/test index (and the cache once UIDs are fetched);
  - ``LindasZefixIndex`` — live, open SPARQL endpoint (no credentials, unlike the Zefix REST API).

Matching reuses the same normalisation + Jaro–Winkler as the entity resolver, so an org→UID match
is as explainable as any other merge.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from sl_resolution.text import jaro_winkler, normalize_org, token_jaccard

# CHE UID format, e.g. CHE-105.962.823
UID_SCHEME = "zefix/UID"


@dataclass(frozen=True)
class ZefixRecord:
    uid: str
    name: str
    legal_form: str | None = None
    canton: str | None = None
    # Multilingual / historical names (DE/FR/IT). A match on any of them anchors to this UID,
    # which is what lets the same organisation declared in different languages merge (#14).
    aliases: tuple[str, ...] = ()

    @property
    def all_names(self) -> tuple[str, ...]:
        return (self.name, *self.aliases)


@dataclass(frozen=True)
class ZefixMatch:
    record: ZefixRecord
    score: float


@runtime_checkable
class ZefixIndex(Protocol):
    def search(self, name: str) -> list[ZefixRecord]:
        """Return candidate records for a name (recall-oriented; scoring happens in resolve_org)."""
        ...


class InMemoryZefixIndex:
    """Offline index over a list of records. Candidate generation = shared normalised token."""

    def __init__(self, records: list[ZefixRecord]) -> None:
        self._records = records
        # Index tokens across all language variants so any of them can recall the record.
        self._tokens: list[tuple[set[str], ZefixRecord]] = [
            ({tok for n in r.all_names for tok in normalize_org(n).split()}, r) for r in records
        ]

    def search(self, name: str) -> list[ZefixRecord]:
        q = set(normalize_org(name).split())
        if not q:
            return []
        return [r for toks, r in self._tokens if q & toks]


def resolve_org(
    name: str,
    index: ZefixIndex,
    *,
    threshold: float = 0.92,
    min_token_overlap: float = 0.6,
) -> ZefixMatch | None:
    """Best Zefix record for ``name`` — but only a *safe* one.

    Jaro–Winkler alone is prefix-biased: it scores "Schweizerischer Gewerbeverband" against
    "Schweizerischer Feuerwehrverband" at ~0.94 because they share a long lead, even though they
    are different national associations. A false UID anchor would merge distinct orgs, so we gate
    on token overlap (Jaccard) first — distinct distinctive tokens drop the match — and only then
    accept the highest Jaro–Winkler above ``threshold``.
    """
    target = normalize_org(name)
    if not target:
        return None
    best: ZefixMatch | None = None
    for rec in index.search(name):
        for n in rec.all_names:  # match the best-fitting language/alias variant
            cand = normalize_org(n)
            if token_jaccard(target, cand) < min_token_overlap:
                continue  # different distinctive tokens → not the same org
            score = jaro_winkler(target, cand)
            if score >= threshold and (best is None or score > best.score):
                best = ZefixMatch(record=rec, score=score)
    return best


class LindasZefixIndex:
    """Live backend over the open LINDAS SPARQL endpoint. Best-effort: returns [] on any error so
    resolution degrades gracefully to name-only matching when offline."""

    def __init__(
        self,
        endpoint: str = "https://lindas.admin.ch/query",
        *,
        timeout: float = 20.0,
        limit: int = 20,
    ) -> None:
        self._endpoint = endpoint
        self._timeout = timeout
        self._limit = limit

    def search(self, name: str) -> list[ZefixRecord]:
        tokens = [t for t in normalize_org(name).split() if t]
        if not tokens:
            return []
        # Use the most distinctive (longest) token as the recall needle: a common lead word like
        # "schweizerischer" matches thousands and the LIMIT would crowd out the real record.
        needle = max(tokens, key=len).replace('"', "").replace("\\", "")
        query = (
            "PREFIX schema: <http://schema.org/> "
            "SELECT ?company ?name ?id WHERE { "
            "?company a <https://schema.ld.admin.ch/ZefixOrganisation> ; "
            "schema:legalName ?name ; schema:identifier ?id . "
            f'FILTER(CONTAINS(LCASE(STR(?name)), "{needle}")) '
            'FILTER(CONTAINS(STR(?id), "/UID/")) '
            f"}} LIMIT {self._limit}"
        )
        try:
            import httpx

            resp = httpx.get(
                self._endpoint,
                params={"query": query},
                headers={"Accept": "application/sparql-results+json"},
                timeout=self._timeout,
            )
            resp.raise_for_status()
            rows = resp.json().get("results", {}).get("bindings", [])
        except Exception:
            # network blip, SPARQL change, or bad payload. Degrade to name-only matching instead.
            return []
        out: list[ZefixRecord] = []
        for row in rows:
            raw = row.get("id", {}).get("value", "")
            uid = _format_uid(raw.rsplit("/UID/", 1)[-1]) if "/UID/" in raw else ""
            label = row.get("name", {}).get("value", "")
            if uid and label:
                out.append(ZefixRecord(uid=uid, name=label))
        return out


def _format_uid(raw: str) -> str:
    """Canonical CHE-###.###.### form. ``CHE107820275`` → ``CHE-107.820.275``."""
    digits = "".join(ch for ch in raw if ch.isdigit())
    if not raw.upper().startswith("CHE") or len(digits) != 9:
        return raw  # leave anything unexpected untouched
    return f"CHE-{digits[0:3]}.{digits[3:6]}.{digits[6:9]}"
