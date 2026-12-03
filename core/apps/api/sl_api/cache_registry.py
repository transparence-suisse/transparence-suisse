"""Cross-module registry of ``@lru_cache`` wrappers that must be invalidated together.

Each ``@app.get`` endpoint backed by an ``@lru_cache(maxsize=1)`` precompute (centrality, bridges,
interlocks, …) registers itself here via :func:`register`. The refresh worker, the lifespan warm-up
loop and any future "force rebuild" path then iterate the registry instead of maintaining their own
hardcoded list — which previously fell out of sync silently (e.g. ``_demographics`` was warmed by
nobody and ``_path`` could end up stale after a snapshot refresh).

Two registry layers:

- :data:`_CACHED` — the in-process per-endpoint lru_caches. Cleared after a successful refresh so
  the next request rebuilds against the new graph state.
- :data:`_GRAPH_STATE_RESETTERS` — the build-once caches (``get_state``) themselves. Cleared
  *before* the cached endpoints so any new endpoint computation reads from the fresh state.

A single :func:`invalidate_all` walks both. The lifespan warmer reads :func:`cached_views` for
the precompute set so it warms exactly what will be invalidated.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import _lru_cache_wrapper

_CACHED: list[_lru_cache_wrapper] = []
_GRAPH_STATE_RESETTERS: list[Callable[[], None]] = []


def register[T: Callable[..., object]](func: T) -> T:
    """Decorator: tag an ``lru_cache``-wrapped function as part of the registry.

    Idempotent — re-importing the module won't double-register. Returns ``func`` unchanged so the
    call site reads as normal: ``@register \n @lru_cache(maxsize=1) \n def _foo(): ...``.
    """
    if not hasattr(func, "cache_clear"):
        raise TypeError(
            f"register() expects an lru_cache-wrapped callable; got {type(func).__name__}"
        )
    if func not in _CACHED:
        _CACHED.append(func)  # type: ignore[arg-type]
    return func


def register_state_resetter(func: Callable[[], None]) -> Callable[[], None]:
    """Register a no-arg callable that drops a graph-state-level cache (e.g. ``get_state``)."""
    if func not in _GRAPH_STATE_RESETTERS:
        _GRAPH_STATE_RESETTERS.append(func)
    return func


def cached_views() -> tuple[_lru_cache_wrapper, ...]:
    """The registered per-endpoint lru_caches — used by the lifespan warmer."""
    return tuple(_CACHED)


def invalidate_all() -> None:
    """Drop every registered cache. Graph-state resetters fire first so any subsequent
    recompute reads the rebuilt state, not a stale snapshot."""
    for reset in _GRAPH_STATE_RESETTERS:
        reset()
    for func in _CACHED:
        func.cache_clear()
