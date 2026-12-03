"""Make workspace packages importable during tests without an editable install.

In production these are installed via ``uv sync``; this shim keeps ``pytest`` runnable from a
bare checkout (the dev environment here has no uv). The actual ``sys.path`` wiring lives in
``scripts/_bootstrap.py`` so the same list of source roots exists in exactly one place across
the repo (CI scripts, dev entrypoint, pytest).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
import _bootstrap  # noqa: F401 — side-effects on sys.path
