"""PolitNews aggregator endpoint. Pure pass-through to ``sl_api.news.aggregate``."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from sl_api import news as _news

router = APIRouter()


@router.get("/api/news")
def news(force: bool = False) -> dict[str, Any]:
    """Aggregated Swiss political news from publisher RSS / ATOM feeds.

    Current sources: SRF Schweiz, Tages-Anzeiger Politik, NZZ Schweiz, 24 heures Politique,
    Le Temps. Title + summary + link only — never republishing full text. Cached in-process for
    ~15 minutes per feed; pass ``force=true`` to bypass the cache for the current request.
    """
    return _news.aggregate(force_refresh=force)
