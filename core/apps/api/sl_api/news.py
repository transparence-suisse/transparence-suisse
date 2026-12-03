"""PolitNews: Swiss political RSS/ATOM aggregator.

Pulls a handful of official + reputable public feeds (parlament.ch, admin.ch press releases,
SRF Schweiz, Swissinfo) and normalises them into one chronological list. Every item carries the
original source URL — we never republish full article text, only the title + short summary that
RSS itself is designed for. SwissLobby's stance forbids news scraping; RSS is the public
designed-for-aggregation interface, with the source attribution baked into the format.

Strict pass-through: no editorialising, no auto-linking to entities in the graph (would assert a
connection where there is none). A reader uses the page to skim, then clicks out to the publisher.

Cached in-process for ~15 minutes per feed to be polite. The cache is keyed by feed URL.
"""

from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

# defusedxml's drop-in replacement protects the parser from billion-laughs / external-entity
# attacks. The publishers we fetch are reputable, but the feeds travel over the public Internet —
# cheap defence-in-depth.
import defusedxml.ElementTree as ET
import httpx

CACHE_TTL_SECONDS = 15 * 60
FETCH_TIMEOUT_SECONDS = 6.0
USER_AGENT = "SwissLobby-transparency-bot/0.1 (politnews aggregator)"

SourceKind = Literal["official", "broadcaster", "other"]


@dataclass(frozen=True)
class Feed:
    name: str
    url: str
    kind: SourceKind
    language: str  # ISO 639-1


# Public Swiss political feeds, verified to serve valid RSS / ATOM today. Each URL is the most
# politics-focused feed the publisher offers — broader "Recent" / "All articles" feeds were
# dropped because they leaked sport + culture into a page named PolitNews.
#
# Languages are intentionally mixed (DE + FR) so readers from either community see native content.
#
# What's *not* here: admin.ch / bundesrat / parliament.ch — the Federal Chancellery's "official"
# RSS endpoints kept moving and currently 404 or return HTML, so they were dropped rather than
# noisily fail every refresh. If the official feeds stabilise, add them back here.
FEEDS: tuple[Feed, ...] = (
    Feed(
        name="SRF — Schweiz",
        url="https://www.srf.ch/news/bnf/rss/1646",
        kind="broadcaster",
        language="de",
    ),
    Feed(
        name="Tages-Anzeiger — Politik",
        url="https://www.tagesanzeiger.ch/rss.html?category=politik",
        kind="other",
        language="de",
    ),
    Feed(
        name="NZZ — Schweiz",
        url="https://www.nzz.ch/schweiz.rss",
        kind="other",
        language="de",
    ),
    Feed(
        name="24 heures — Politique",
        url="https://www.24heures.ch/rss.html?category=politique",
        kind="other",
        language="fr",
    ),
    Feed(
        name="Le Temps",
        url="https://www.letemps.ch/articles.rss",
        kind="other",
        language="fr",
    ),
)


@dataclass
class _Cached:
    fetched_at: float
    items: list[dict[str, Any]]
    error: str | None


_cache: dict[str, _Cached] = {}
_cache_lock = threading.Lock()


def _strip_html(s: str) -> str:
    """Drop tags + collapse whitespace from a snippet. Summaries are display-only."""
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\s+", " ", s).strip()


def _parse_datetime(raw: str | None) -> str | None:
    """Best-effort: RFC-822 (RSS), ISO-8601 (ATOM). Returns an ISO-8601 UTC string or None."""
    if not raw:
        return None
    raw = raw.strip()
    # ISO-8601 first (ATOM)
    try:
        # Python's fromisoformat handles trailing 'Z' from 3.11.
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt.astimezone(UTC).isoformat()
    except (ValueError, TypeError):
        pass
    # RFC-822 (RSS) via email.utils.parsedate_to_datetime — handles "GMT" + numeric offsets.
    try:
        from email.utils import parsedate_to_datetime

        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.astimezone(UTC).isoformat()
    except (ValueError, TypeError):
        return None


_ATOM_NS = "{http://www.w3.org/2005/Atom}"
_CONTENT_NS = "{http://purl.org/rss/1.0/modules/content/}"


def _parse_feed(feed: Feed, xml_bytes: bytes) -> list[dict[str, Any]]:
    """Normalise either RSS 2.0 or ATOM 1.0 into our flat item shape."""
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return []

    items: list[dict[str, Any]] = []
    # RSS 2.0: <rss><channel><item>… ;  ATOM: <feed><entry>…
    rss_items = root.findall(".//item")
    if rss_items:
        for it in rss_items:
            title = (it.findtext("title") or "").strip()
            link = (it.findtext("link") or "").strip()
            desc = it.findtext("description") or it.findtext(_CONTENT_NS + "encoded") or ""
            pub = it.findtext("pubDate") or it.findtext("{http://purl.org/dc/elements/1.1/}date")
            if not title or not link:
                continue
            items.append(
                {
                    "title": _strip_html(title),
                    "link": link,
                    "source": feed.name,
                    "source_kind": feed.kind,
                    "language": feed.language,
                    "published_at": _parse_datetime(pub),
                    "summary": _strip_html(desc)[:260] if desc else None,
                }
            )
        return items

    atom_entries = root.findall(_ATOM_NS + "entry")
    for it in atom_entries:
        title = (it.findtext(_ATOM_NS + "title") or "").strip()
        # ATOM: <link href="..." /> on the entry. Prefer rel="alternate", default if absent.
        link_el = None
        for cand in it.findall(_ATOM_NS + "link"):
            if (cand.get("rel") or "alternate") == "alternate":
                link_el = cand
                break
        link = (link_el.get("href") if link_el is not None else "") or ""
        summary = (
            it.findtext(_ATOM_NS + "summary") or it.findtext(_ATOM_NS + "content") or ""
        )
        pub = it.findtext(_ATOM_NS + "published") or it.findtext(_ATOM_NS + "updated")
        if not title or not link:
            continue
        items.append(
            {
                "title": _strip_html(title),
                "link": link,
                "source": feed.name,
                "source_kind": feed.kind,
                "language": feed.language,
                "published_at": _parse_datetime(pub),
                "summary": _strip_html(summary)[:260] if summary else None,
            }
        )
    return items


def _fetch(feed: Feed, *, client: httpx.Client) -> tuple[list[dict[str, Any]], str | None]:
    """Pull a single feed (network + parse). Returns ``(items, error_message_or_None)``.

    Caller is responsible for the client's lifetime — ``aggregate`` always passes the shared
    one. (The previous "optional client" branch was unreachable in practice.)
    """
    try:
        resp = client.get(feed.url)
        resp.raise_for_status()
        items = _parse_feed(feed, resp.content)
        return items, None if items else "no items parsed"
    except httpx.HTTPError as exc:
        return [], f"http: {exc.__class__.__name__}"
    except Exception as exc:
        return [], f"error: {exc.__class__.__name__}"


def _now() -> float:
    return time.time()


def aggregate(*, force_refresh: bool = False) -> dict[str, Any]:
    """Aggregate every feed (or return cached entries when each is still fresh).

    Per-feed caching means a slow / failing source doesn't poison the others — each item set has
    its own TTL. Items are merged, sorted by published_at desc, and capped so the page stays
    readable.
    """
    all_items: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    with httpx.Client(
        headers={"User-Agent": USER_AGENT, "Accept": "application/xml, application/atom+xml"},
        timeout=FETCH_TIMEOUT_SECONDS,
        follow_redirects=True,
    ) as client:
        for feed in FEEDS:
            cache_key = feed.url
            cached = None
            if not force_refresh:
                with _cache_lock:
                    cached = _cache.get(cache_key)
            if (
                cached is not None
                and (_now() - cached.fetched_at) < CACHE_TTL_SECONDS
                and cached.items
            ):
                all_items.extend(cached.items)
                if cached.error:
                    errors.append({"source": feed.name, "error": cached.error})
                continue
            items, error = _fetch(feed, client=client)
            with _cache_lock:
                _cache[cache_key] = _Cached(fetched_at=_now(), items=items, error=error)
            all_items.extend(items)
            if error and not items:
                errors.append({"source": feed.name, "error": error})

    # Sort by published date desc; items without a date sink to the bottom.
    def _sort_key(it: dict[str, Any]) -> str:
        return it.get("published_at") or ""

    all_items.sort(key=_sort_key, reverse=True)
    # Cap; nobody scrolls past 50 items.
    all_items = all_items[:50]
    return {
        "fetched_at": datetime.now(UTC).isoformat(),
        "items": all_items,
        "source_errors": errors,
        "cache_ttl_seconds": CACHE_TTL_SECONDS,
    }
