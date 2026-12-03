#!/usr/bin/env python
"""Dev entrypoint for the SwissLobby API.

Self-bootstraps the workspace packages onto sys.path (no editable install needed), then serves the
FastAPI app with uvicorn. This is the target referenced by .claude/launch.json.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Reuse the scripts/ bootstrap so the path-shim lives in exactly one place.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from _bootstrap import REPO  # noqa: F401 — side-effects on sys.path


def main() -> None:
    import uvicorn
    from sl_api.app import app

    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="info")


if __name__ == "__main__":
    main()
