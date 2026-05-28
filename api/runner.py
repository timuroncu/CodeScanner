"""
Per-scan execution and live-stream registry.

For each scan we keep a :class:`ScanTracker` in memory that:

* persists each event to SQLite (via ``api.db.append_event``)
* fans the event out to any currently-subscribed WebSocket clients
* exposes the latest event sequence number to support replay-from-N

The orchestrator is invoked through :func:`run_scan_background`, which
constructs an emitter wired to the tracker. The CLI path is untouched —
running ``python main.py`` still uses ``utils.progress.NoOpEmitter``.
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
import threading
import uuid
from datetime import datetime
from typing import Any, Optional

from api import db
from utils.progress import ProgressEmitter

logger = logging.getLogger("api.runner")


# ── Tracker ────────────────────────────────────────────────────────────


class ScanTracker:
    """Live state for a single scan, shared across WebSocket subscribers."""

    def __init__(self, scan_id: str) -> None:
        self.scan_id = scan_id
        self.seq = 0
        self.subscribers: list[asyncio.Queue[dict[str, Any]]] = []
        self.lock = threading.Lock()
        self.loop: Optional[asyncio.AbstractEventLoop] = None
        self.finished = asyncio.Event()

    def attach_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop

    def subscribe(self) -> asyncio.Queue[dict[str, Any]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self.subscribers.append(q)
        return q

    def unsubscribe(self, q: asyncio.Queue[dict[str, Any]]) -> None:
        try:
            self.subscribers.remove(q)
        except ValueError:
            pass

    def emit_threadsafe(self, event_type: str, payload: dict[str, Any]) -> None:
        """Called from any thread; persists the event and fans out."""
        with self.lock:
            self.seq += 1
            seq = self.seq
        ts = db.append_event(self.scan_id, seq, event_type, payload)
        event = {"seq": seq, "ts": ts, "type": event_type, "payload": payload}
        if self.loop is not None:
            self.loop.call_soon_threadsafe(self._broadcast, event)

    def _broadcast(self, event: dict[str, Any]) -> None:
        for q in list(self.subscribers):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                logger.warning("subscriber queue full for scan %s; dropping event", self.scan_id)


# ── Registry ───────────────────────────────────────────────────────────


_trackers: dict[str, ScanTracker] = {}
_trackers_lock = threading.Lock()


def get_tracker(scan_id: str) -> Optional[ScanTracker]:
    with _trackers_lock:
        return _trackers.get(scan_id)


def _register_tracker(scan_id: str) -> ScanTracker:
    tracker = ScanTracker(scan_id)
    with _trackers_lock:
        _trackers[scan_id] = tracker
    return tracker


def _drop_tracker(scan_id: str) -> None:
    with _trackers_lock:
        _trackers.pop(scan_id, None)


# ── Emitter wired to a tracker ─────────────────────────────────────────


class WebsocketEmitter(ProgressEmitter):
    def __init__(self, tracker: ScanTracker) -> None:
        self.tracker = tracker

    def emit(self, event_type: str, payload: dict[str, Any]) -> None:
        self.tracker.emit_threadsafe(event_type, payload)


# ── Repo name helper ───────────────────────────────────────────────────


_REPO_URL = re.compile(r"github\.com[:/]+([^/]+)/([^/.]+)")


def repo_name_from_url(url: str) -> str:
    m = _REPO_URL.search(url)
    if m:
        return f"{m.group(1)}/{m.group(2)}"
    return url.rsplit("/", 1)[-1]


# ── Entry point ────────────────────────────────────────────────────────


def new_scan_id() -> str:
    return uuid.uuid4().hex[:16]


async def run_scan_background(scan_id: str, repo_url: str, options: dict[str, Any]) -> None:
    """Run the full pipeline for *scan_id* and persist results.

    The orchestrator is imported lazily so the FastAPI process starts
    fast and so import-time errors in optional agents don't block boot.
    """
    tracker = _register_tracker(scan_id)
    tracker.attach_loop(asyncio.get_running_loop())

    # Mirror python logging into the event stream so the UI's "Live log"
    # panel can show the same lines the CLI prints.
    log_handler = _ScanLogHandler(tracker)
    logging.getLogger().addHandler(log_handler)

    # Apply per-scan option overrides via env vars (cleanest way given
    # the existing Pydantic settings singleton).
    _apply_option_overrides(options)

    emitter = WebsocketEmitter(tracker)

    try:
        from pipeline.orchestrator import PipelineOrchestrator

        orchestrator = PipelineOrchestrator(emitter=emitter)
        report = await orchestrator.run(repo_url)
    except Exception as exc:  # noqa: BLE001
        logger.exception("scan %s failed", scan_id)
        tracker.emit_threadsafe("scan.failed", {"error": str(exc), "stage": "unknown"})
        db.mark_scan_failed(scan_id, str(exc))
        tracker.finished.set()
        logging.getLogger().removeHandler(log_handler)
        return

    # Persist the report file path + summary on the scan row.
    report_path = _resolve_latest_report_path(report.repository.name)
    summary = report.summary
    db.mark_scan_done(
        scan_id,
        duration_seconds=summary.scan_duration_seconds,
        risk_score=summary.risk_score,
        total_findings=summary.total_findings,
        true_positives=summary.true_positives,
        false_positives=summary.false_positives,
        fixes_verified=summary.fixes_verified,
        report_path=report_path,
    )
    tracker.finished.set()
    logging.getLogger().removeHandler(log_handler)


# ── Helpers ────────────────────────────────────────────────────────────


def _apply_option_overrides(options: dict[str, Any]) -> None:
    """Translate UI-supplied scan options into the env vars the
    ``config.settings.Settings`` singleton reads from."""
    if "enable_auto_fix" in options:
        os.environ["ENABLE_AUTO_FIX"] = "true" if options["enable_auto_fix"] else "false"
    if "enable_verification" in options:
        os.environ["ENABLE_VERIFICATION"] = "true" if options["enable_verification"] else "false"
    if "confidence_threshold" in options:
        os.environ["CONFIDENCE_THRESHOLD"] = str(int(options["confidence_threshold"]))
    # Invalidate the lru_cache so the next get_settings() sees the new values.
    from config.settings import get_settings
    get_settings.cache_clear()  # type: ignore[attr-defined]


def _resolve_latest_report_path(repo_name: str) -> Optional[str]:
    """Find the most recent JSON report file the reporting stage just wrote."""
    from config.settings import get_settings
    settings = get_settings()
    report_dir = settings.REPORT_DIR
    try:
        entries = [
            os.path.join(report_dir, f)
            for f in os.listdir(report_dir)
            if f.startswith(repo_name) and f.endswith("_report.json")
        ]
    except FileNotFoundError:
        return None
    if not entries:
        return None
    return max(entries, key=os.path.getmtime)


class _ScanLogHandler(logging.Handler):
    """Forwards python log records as `log` progress events."""

    def __init__(self, tracker: ScanTracker) -> None:
        super().__init__()
        self.tracker = tracker
        self.setLevel(logging.INFO)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = self.format(record)
        except Exception:  # noqa: BLE001
            msg = record.getMessage()
        self.tracker.emit_threadsafe(
            "log",
            {
                "level": record.levelname,
                "message": msg,
                "logger": record.name,
            },
        )
