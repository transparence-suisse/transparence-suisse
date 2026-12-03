"""SwissLobby dev API (FastAPI) — composition root.

Read-only, fully-sourced views over the canonical graph. Every entity and edge is returned with
its provenance back-references; analytics are explicitly labelled DERIVED and never framed as
judgments (ADR 0002).

This file is intentionally small. Each topic-scoped router lives in :mod:`sl_api.routers`; the
lifespan hook warms the registered cached endpoints in a background thread. To add a new endpoint
add it to the appropriate router (or create a new one + register it in
:mod:`sl_api.routers.__init__`) — the cache invalidation, warmer, and refresh integration are
all driven from the registry, so nothing else needs to change.
"""

from __future__ import annotations

import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI

from sl_api.cache_registry import cached_views
from sl_api.routers import register as register_routers


def _warm_caches() -> None:
    """Precompute the heavy cached views in the background so no request waits on a cold start.

    Betweenness centrality is ~25 s on the live graph; running it here at boot (off the request
    path) means the first /api/centrality call is served from the warm cache. The set of things
    to warm is drawn from the cache registry so this never falls out of sync with the set the
    refresh worker invalidates.
    """
    for warm in cached_views():
        with suppress(Exception):  # warming is best-effort; never crash startup
            warm()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    threading.Thread(target=_warm_caches, daemon=True).start()
    yield


app = FastAPI(
    title="SwissLobby Transparency API",
    description=(
        "Read-only, source-backed views over the Swiss institutional graph. "
        "Structural descriptors only — never indicators of wrongdoing or intent."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

register_routers(app)

__all__ = ["app"]
