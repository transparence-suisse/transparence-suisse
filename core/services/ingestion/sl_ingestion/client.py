"""A polite, paged OData v3 client.

The Swiss Parliament service is public infrastructure with no auth, so we behave well:
client-side rate limiting (token-bucket), bounded retries with exponential backoff, a
descriptive User-Agent, and small pages (the service errors on large Voting/Transcript pulls).
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

import httpx


@dataclass
class RateLimiter:
    """Simple token bucket: at most ``rate`` requests per second on average."""

    rate: float
    _last: float = field(default=0.0, init=False)

    def wait(self) -> None:
        if self.rate <= 0:
            return
        min_interval = 1.0 / self.rate
        elapsed = time.monotonic() - self._last
        if elapsed < min_interval:
            time.sleep(min_interval - elapsed)
        self._last = time.monotonic()


class ODataClient:
    """Minimal OData v3 reader returning JSON records, transparently following paging."""

    def __init__(
        self,
        base_url: str,
        *,
        user_agent: str = "SwissLobby-transparency-bot/0.1",
        requests_per_second: float = 2.0,
        max_retries: int = 5,
        page_size: int = 200,
        timeout: float = 30.0,
        backoff_base: float = 2.0,
        client: httpx.Client | None = None,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._limiter = RateLimiter(requests_per_second)
        self._max_retries = max_retries
        self._page_size = page_size
        self._backoff_base = backoff_base
        self._client = client or httpx.Client(
            headers={"User-Agent": user_agent, "Accept": "application/json"},
            timeout=timeout,
            follow_redirects=True,
        )

    def _get(self, url: str, params: dict[str, Any]) -> dict[str, Any]:
        last_exc: Exception | None = None
        for attempt in range(self._max_retries):
            self._limiter.wait()
            try:
                resp = self._client.get(url, params=params)
                if resp.status_code in (429, 500, 502, 503, 504):
                    raise httpx.HTTPStatusError(
                        f"retryable {resp.status_code}", request=resp.request, response=resp
                    )
                resp.raise_for_status()
                data: dict[str, Any] = resp.json()
                return data
            except (httpx.HTTPError, ValueError) as exc:
                last_exc = exc
                if self._backoff_base > 0:
                    time.sleep(min(self._backoff_base**attempt, 30.0))
        raise RuntimeError(
            f"OData GET failed after {self._max_retries} retries: {url}"
        ) from last_exc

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
        """Yield all records of ``entity_set``, paging with $top/$skip until exhausted.

        OData v3 JSON wraps rows under ``{"d": {"results": [...]}}`` (or ``{"d": [...]}``).
        ``Language`` is a Parliament-specific filter dimension for localized rows. ``orderby``
        passes through as ``$orderby`` (e.g. ``"VoteEnd desc"``) — handy for "most recent N".
        """
        url = f"{self._base}/{entity_set}"
        skip = 0
        yielded = 0
        base_filter = f"Language eq '{language}'"
        full_filter = f"{base_filter} and ({filter_})" if filter_ else base_filter
        while True:
            params: dict[str, Any] = {
                "$format": "json",
                "$top": self._page_size,
                "$skip": skip,
                "$filter": full_filter,
            }
            if select:
                params["$select"] = select
            if orderby:
                params["$orderby"] = orderby
            payload = self._get(url, params)
            rows = _unwrap(payload)
            if not rows:
                return
            for row in rows:
                yield row
                yielded += 1
                if max_records is not None and yielded >= max_records:
                    return
            if len(rows) < self._page_size:
                return
            skip += self._page_size

    def close(self) -> None:
        self._client.close()


def _unwrap(payload: dict[str, Any]) -> list[dict[str, Any]]:
    d = payload.get("d", payload)
    if isinstance(d, dict) and "results" in d:
        return list(d["results"])
    if isinstance(d, list):
        return d
    return []
