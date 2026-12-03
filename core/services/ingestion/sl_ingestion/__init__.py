"""SwissLobby ingestion — connectors that turn public Swiss data into Tier-1 observations."""

from sl_ingestion.client import ODataClient, RateLimiter

__all__ = ["ODataClient", "RateLimiter"]
