"""Admin endpoints: liveness probe, refresh-job control, root JSON pointer."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from sl_api import refresh as _refresh
from sl_api.graph_state import get_state

router = APIRouter()


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/api/refresh/status")
def refresh_status() -> dict[str, Any]:
    """Current state of the background refresh job (idle, running, per-step exit codes).

    The subprocess log tail and exception texts stay server-side: they can carry paths and
    tracebacks, so the HTTP response names only the failed steps."""
    return _public_status(_refresh.status())


def _public_status(st: dict[str, Any]) -> dict[str, Any]:
    failed = [s["name"] for s in st.get("steps", []) if s.get("status") == "failed"]
    out = {k: v for k, v in st.items() if k not in ("log_tail", "error")}
    out["failed_steps"] = failed
    out["error"] = ("failed: " + ", ".join(failed)) if failed else (
        "refresh failed" if st.get("error") else None
    )
    return out


@router.post("/api/refresh")
def refresh_start(votes: int = 30) -> dict[str, Any]:
    """Kick off the full refresh chain (snapshot + all sidecars) in the background.

    Gated behind ``SL_ALLOW_REFRESH=true``. Only one job runs at a time + a server-side cool-down
    between runs. Status codes are disambiguated:

    - 403 — refresh disabled.
    - 423 Locked — another refresh is already running.
    - 429 Too Many Requests — cool-down window still active.
    """
    try:
        return _public_status(_refresh.start(votes=votes))
    except _refresh.RefreshDisabled as exc:
        raise HTTPException(status_code=403, detail="refresh is disabled (SL_ALLOW_REFRESH)") from exc
    except _refresh.RefreshBusy as exc:
        raise HTTPException(status_code=423, detail="a refresh is already running") from exc
    except _refresh.RefreshCoolingDown as exc:
        raise HTTPException(status_code=429, detail="refresh cool-down still active") from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=500, detail="refresh script not found") from exc


@router.get("/")
def index() -> dict[str, Any]:
    """Minimal JSON pointer at the API root. The published reader is the static site in site/ at the repository root."""
    state = get_state()
    return {
        "service": "SwissLobby Transparency API",
        "version": "0.1.0",
        "data_source": state.source,
        "ui": "http://127.0.0.1:3000",
        "docs": "/docs",
        "endpoints": [
            "/api/summary",
            "/api/entities",
            "/api/entities/{id}",
            "/api/analytics",
            "/api/insights",
            "/api/centrality",
            "/api/bridges",
            "/api/tenure",
            "/api/demographics",
            "/api/voting",
            "/api/sectors",
            "/api/sector/{name}",
            "/api/party/{name}",
            "/api/canton/{name}",
            "/api/compare?a=&b=",
            "/api/correlation",
            "/api/graph",
            "/api/ego/{id}",
            "/api/observations/{id}",
            "/api/edges/{id}/evidence",
            "/api/path?a=&b=",
            "/api/news",
            "/api/refresh",
            "/health",
        ],
    }
