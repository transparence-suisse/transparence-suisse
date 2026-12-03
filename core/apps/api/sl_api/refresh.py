"""Background job: re-run the ingest pipeline + sidecar fetchers so the graph isn't stuck on one
snapshot.

A single in-process job manager runs through a configurable list of "steps", each a Python script
in ``scripts/``. The default sequence is:

1. ``ingest_live.py --votes N`` — the canonical parliament snapshot.
2. ``fetch_business.py`` — legislative business side-car (aggregate by sector and type).
3. ``fetch_photos.py`` — Wikimedia portraits side-car.
4. ``fetch_votes.py`` — roll-call cohesion per party / agreement per party pair side-car.
5. ``fetch_zefix_uids.py`` — federal UID anchors side-car.

Steps run sequentially: rate-limits to publishers and reduced subprocess concurrency outweigh the
parallelism win for a once-an-hour refresh. Each step's stdout is streamed into the rolling tail
so the UI can watch the pipeline progress. A step's non-zero exit aborts the rest of the chain.

On the canonical snapshot completing successfully the in-process cache registry fires so the next
API request rebuilds against the new data. Side-car fetchers don't need a cache reset because the
:mod:`sl_api.loaders` module already mtime-invalidates per-file.

Gated by ``SL_ALLOW_REFRESH``. The dev API binds to 127.0.0.1 by default, but we still want
explicit consent before letting an HTTP caller spawn subprocesses on the host.
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = REPO_ROOT / "scripts"

# Cap the captured tail so a runaway log doesn't grow unbounded in memory.
LOG_TAIL_LINES = 120
_DEFAULT_COOLDOWN = 5 * 60


def cooldown_seconds() -> int:
    """Read ``SL_REFRESH_COOLDOWN_SECONDS`` dynamically per call.

    Reading on every call (instead of caching at import time) lets an operator change the value
    without a server restart — useful in tests and during incident response when a longer cool-down
    is wanted to slow accidental refresh storms.
    """
    raw = os.environ.get("SL_REFRESH_COOLDOWN_SECONDS")
    if not raw:
        return _DEFAULT_COOLDOWN
    try:
        return max(0, int(raw))
    except ValueError:
        return _DEFAULT_COOLDOWN


# Kept as a constant alias for back-compat with code that already imported the symbol; reads the
# *current* env value via the function above so changes apply immediately.
DEFAULT_COOLDOWN_SECONDS = cooldown_seconds()


@dataclass(frozen=True)
class Step:
    """One subprocess step. ``args`` are appended to ``[python, scripts/<script>]``."""

    name: str  # short label shown in the UI / log tail
    script: str  # filename in scripts/
    args: tuple[str, ...] = ()
    # If True, a non-zero exit aborts the whole chain. Set False on best-effort side-cars
    # (a Wikimedia 503 shouldn't void a successful parliament-snapshot refresh).
    required: bool = True


def default_steps(*, votes: int = 30) -> tuple[Step, ...]:
    """The canonical refresh sequence: snapshot first, then every side-car. The user clicks one
    button and the entire "Data as of" column in the footer moves forward."""
    return (
        Step("snapshot", "ingest_live.py", ("--votes", str(votes))),
        Step("business", "fetch_business.py", required=False),
        Step("photos", "fetch_photos.py", required=False),
        Step("votes", "fetch_votes.py", required=False),
        Step("zefix", "fetch_zefix_uids.py", required=False),
    )


def is_allowed() -> bool:
    """The endpoint is gated behind an env flag so a fresh checkout is safe-by-default."""
    return os.environ.get("SL_ALLOW_REFRESH", "").lower() in {"1", "true", "yes", "on"}


# ---------------------------------------------------------------------------
# Status types
# ---------------------------------------------------------------------------

JobStatus = Literal["idle", "running", "succeeded", "failed"]
StepStatus = Literal["pending", "running", "ok", "failed", "skipped"]


@dataclass
class _StepState:
    name: str
    script: str
    required: bool
    status: StepStatus = "pending"
    started_at: float | None = None
    finished_at: float | None = None
    exit_code: int | None = None


@dataclass
class _State:
    status: JobStatus = "idle"
    started_at: float | None = None
    finished_at: float | None = None
    pid: int | None = None
    error: str | None = None
    current_step: str | None = None
    steps: list[_StepState] = field(default_factory=list)
    log_tail: deque[str] = field(default_factory=lambda: deque(maxlen=LOG_TAIL_LINES))


_state = _State()
_lock = threading.Lock()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def _now() -> float:
    return time.time()


def _iso(ts: float | None) -> str | None:
    if ts is None:
        return None
    return datetime.fromtimestamp(ts, tz=UTC).isoformat()


def _serialise_step(s: _StepState) -> dict[str, Any]:
    return {
        "name": s.name,
        "script": s.script,
        "required": s.required,
        "status": s.status,
        "started_at": _iso(s.started_at),
        "finished_at": _iso(s.finished_at),
        "exit_code": s.exit_code,
    }


def status() -> dict[str, Any]:
    """Snapshot the current job state for the UI to poll. Always returns the same shape so the
    client never has to special-case ``None``."""
    with _lock:
        return {
            "status": _state.status,
            "running": _state.status == "running",
            "started_at": _iso(_state.started_at),
            "finished_at": _iso(_state.finished_at),
            "pid": _state.pid,
            "error": _state.error,
            "current_step": _state.current_step,
            "steps": [_serialise_step(s) for s in _state.steps],
            "log_tail": list(_state.log_tail),
            "allowed": is_allowed(),
            "cooldown_seconds": cooldown_seconds(),
            "ready_again_at": _iso(
                (_state.finished_at + cooldown_seconds()) if _state.finished_at else None
            ),
        }


class RefreshBusy(RuntimeError):
    """Another refresh job is already running."""


class RefreshCoolingDown(RuntimeError):
    """The cool-down window is still active."""


class RefreshDisabled(RuntimeError):
    """``SL_ALLOW_REFRESH`` is not set."""


def _can_start_now() -> tuple[bool, Exception | None]:
    if _state.status == "running":
        return False, RefreshBusy("a refresh is already in progress")
    if _state.finished_at is not None:
        wait = (_state.finished_at + cooldown_seconds()) - _now()
        if wait > 0:
            return False, RefreshCoolingDown(f"cool-down active — try again in ~{int(wait)}s")
    return True, None


def start(*, votes: int = 30) -> dict[str, Any]:
    """Spawn the configured step chain in a background thread.

    Returns the new status payload. Raises :class:`RefreshDisabled` /
    :class:`RefreshBusy` / :class:`RefreshCoolingDown` so the API layer can translate to distinct
    HTTP status codes (403 / 423 / 429) instead of overloading 409 for all three.
    """
    steps = default_steps(votes=votes)
    with _lock:
        # Single env-check + cool-down check inside the lock so a sneaky race between two
        # near-simultaneous POSTs can't both observe an allowed-and-idle state.
        if not is_allowed():
            raise RefreshDisabled("refresh is disabled (set SL_ALLOW_REFRESH=true)")
        ok, exc = _can_start_now()
        if not ok:
            assert exc is not None
            raise exc
        # Validate scripts exist up-front: surface a clear error instead of a mid-chain failure.
        for s in steps:
            if not (SCRIPTS_DIR / s.script).exists():
                raise FileNotFoundError(f"missing script: scripts/{s.script}")
        _state.status = "running"
        _state.started_at = _now()
        _state.finished_at = None
        _state.pid = None
        _state.error = None
        _state.current_step = steps[0].name
        _state.steps = [
            _StepState(name=s.name, script=s.script, required=s.required) for s in steps
        ]
        _state.log_tail.clear()

    threading.Thread(target=_run, args=(steps,), daemon=True, name="sl-refresh").start()
    return status()


def _run(steps: tuple[Step, ...]) -> None:
    """Subprocess worker. Streams stdout into the rolling tail; never raises out of here.

    On a successful chain that includes the canonical snapshot, the cache registry fires so the
    next API request rebuilds against the new graph state. Step state is looked up by name (not
    by positional index) so a future reorder of ``default_steps`` can't silently desync the
    mutation site from the entry it's mutating.
    """
    by_name = {s.name: s for s in _state.steps}
    chain_ok = True
    for step in steps:
        st = by_name[step.name]
        if not chain_ok and step.required:
            with _lock:
                st.status = "skipped"
                _state.log_tail.append(f"==== SKIP {step.name} (prior required step failed)")
            continue
        with _lock:
            _state.current_step = step.name
            st.status = "running"
            st.started_at = _now()
            _state.log_tail.append(f"==== START {step.name} ({step.script})")

        code, error = _run_step(step)
        with _lock:
            st.finished_at = _now()
            st.exit_code = code
            if code == 0:
                st.status = "ok"
                _state.log_tail.append(f"==== OK   {step.name} (exit 0)")
            else:
                st.status = "failed"
                _state.log_tail.append(
                    f"==== FAIL {step.name} (exit {code}{f': {error}' if error else ''})"
                )
                # Record EVERY failure in the top-level error so the UI never shows ✓ when a
                # non-required step failed. Required failures additionally abort the chain.
                fail_msg = f"{step.name} failed: {error or f'exit {code}'}"
                _state.error = (
                    f"{_state.error}; {fail_msg}" if _state.error else fail_msg
                )
                if step.required:
                    chain_ok = False

    if chain_ok:
        _drop_caches()

    with _lock:
        _state.status = "succeeded" if chain_ok else "failed"
        _state.finished_at = _now()
        _state.pid = None
        _state.current_step = None


def _run_step(step: Step) -> tuple[int, str | None]:
    """Stream one subprocess's output into the rolling tail and return ``(exit_code, error)``."""
    args = [sys.executable, str(SCRIPTS_DIR / step.script), *step.args]
    try:
        # ``args`` is built from hard-coded constants + integers validated upstream; no
        # user-controlled string reaches argv. The S603 noqa is the auditable contract.
        proc = subprocess.Popen(  # noqa: S603 — args constructed from trusted constants
            args,
            cwd=str(REPO_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
    except OSError as exc:
        # Details go to the server log only; the job state (served over HTTP) gets a fixed text.
        print(f"[refresh] failed to spawn {step.name}: {exc!r}", file=sys.stderr)
        return -1, "failed to spawn"

    with _lock:
        _state.pid = proc.pid

    assert proc.stdout is not None
    # Batch log lines into small bursts before acquiring the lock — chatty ingest output (parl
    # OData log spam can be hundreds of lines/sec) shouldn't grab the lock per-line.
    batch: list[str] = []
    BATCH_SIZE = 16
    try:
        for line in proc.stdout:
            line = line.rstrip()
            if not line:
                continue
            batch.append(line)
            if len(batch) >= BATCH_SIZE:
                with _lock:
                    _state.log_tail.extend(batch)
                batch.clear()
        if batch:
            with _lock:
                _state.log_tail.extend(batch)
    finally:
        proc.wait()

    return proc.returncode, None


def _drop_caches() -> None:
    """Drop every registered in-process cache on success — single source of truth, replaces a
    hand-maintained list that previously could silently fall out of sync with new endpoints."""
    try:
        from sl_api.cache_registry import invalidate_all

        invalidate_all()
    except Exception as exc:  # pragma: no cover — keep the manager alive on plumbing bugs
        with _lock:
            _state.error = "snapshot written but cache invalidation failed"
        print(f"[refresh] cache invalidation failed: {exc!r}", file=sys.stderr)
