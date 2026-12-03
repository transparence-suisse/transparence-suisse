"""Topic-scoped FastAPI routers.

Each module mounts a slice of the API surface. They share helpers via :mod:`sl_api._helpers` and
the cross-state cache registry via :mod:`sl_api.cache_registry`, so the wiring stays in one place.

``register(app)`` is the single function ``sl_api.app`` calls; it includes every router below
and is the place to add any new one. Keeping this as one file (rather than peeking inside the
modules) means the route set is grep-able without opening ``app.py``.
"""

from __future__ import annotations

from fastapi import FastAPI

from sl_api.routers import (
    admin,
    entities,
    network,
    news,
    provenance,
    views,
)


def register(app: FastAPI) -> None:
    """Mount every router on ``app``. Call once from the FastAPI module."""
    for module in (admin, news, provenance, entities, network, views):
        app.include_router(module.router)
