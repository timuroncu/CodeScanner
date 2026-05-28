"""
Scan REST endpoints and WebSocket stream.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from datetime import datetime
from typing import Any

from fastapi import APIRouter, BackgroundTasks, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from api import db, runner
from api.models import (
    CreateScanRequest,
    CreateScanResponse,
    ScanDetailResponse,
    ScanListItem,
    ScanListResponse,
)

logger = logging.getLogger("api.routes.scans")
router = APIRouter(prefix="/api/scans", tags=["scans"])


# ── REST ───────────────────────────────────────────────────────────────


@router.post("", response_model=CreateScanResponse, status_code=202)
async def create_scan(req: CreateScanRequest, background_tasks: BackgroundTasks) -> CreateScanResponse:
    scan_id = runner.new_scan_id()
    repo_name = runner.repo_name_from_url(req.repo_url)
    db.insert_scan(scan_id, req.repo_url, repo_name, req.options.model_dump())

    created_at = datetime.utcnow().isoformat() + "Z"
    background_tasks.add_task(
        runner.run_scan_background, scan_id, req.repo_url, req.options.model_dump()
    )
    return CreateScanResponse(scan_id=scan_id, status="running", created_at=created_at)


@router.get("", response_model=ScanListResponse)
async def list_scans() -> ScanListResponse:
    rows = db.list_scans()
    return ScanListResponse(scans=[ScanListItem(**r) for r in rows])


@router.get("/{scan_id}", response_model=ScanDetailResponse)
async def get_scan(scan_id: str) -> ScanDetailResponse:
    row = db.get_scan(scan_id)
    if row is None:
        raise HTTPException(404, "scan not found")

    events = db.load_events(scan_id)

    if row["status"] == "done":
        report = _load_report_file(row.get("report_path"))
        return ScanDetailResponse(id=scan_id, status="done", report=report, events=events)

    if row["status"] == "failed":
        return ScanDetailResponse(id=scan_id, status="failed", error=row.get("error"), events=events)

    # running — derive current stage + agent rows from events
    current_stage, stages_completed, agents = _derive_running_state(events)
    return ScanDetailResponse(
        id=scan_id,
        status="running",
        current_stage=current_stage,
        stages_completed=stages_completed,
        agents=agents,
        events=events,
    )


@router.get("/{scan_id}/report.json")
async def get_raw_report(scan_id: str) -> FileResponse:
    row = db.get_scan(scan_id)
    if row is None or row["status"] != "done" or not row.get("report_path"):
        raise HTTPException(404, "no report available")
    path = row["report_path"]
    if not os.path.exists(path):
        raise HTTPException(410, "report file no longer exists on disk")
    return FileResponse(path, media_type="application/json", filename=os.path.basename(path))


@router.delete("/{scan_id}", status_code=204)
async def delete_scan(scan_id: str) -> None:
    db.delete_scan(scan_id)


# ── WebSocket ──────────────────────────────────────────────────────────


@router.websocket("/{scan_id}/stream")
async def scan_stream(ws: WebSocket, scan_id: str) -> None:
    """Replay buffered events, then stream new ones live."""
    await ws.accept()
    try:
        row = db.get_scan(scan_id)
        if row is None:
            await ws.send_json({"type": "error", "payload": {"error": "scan not found"}})
            await ws.close(code=1011)
            return

        # 1. Replay everything we've persisted so far.
        for event in db.load_events(scan_id):
            await ws.send_json(event)

        # 2. If the scan is already finished, we're done.
        if row["status"] != "running":
            await ws.close(code=1000)
            return

        # 3. Otherwise subscribe to live events.
        tracker = runner.get_tracker(scan_id)
        if tracker is None:
            # Scan died between the row read and now.
            await ws.close(code=1011)
            return

        queue = tracker.subscribe()
        try:
            while True:
                event = await queue.get()
                await ws.send_json(event)
                if event["type"] in ("scan.completed", "scan.failed"):
                    break
        finally:
            tracker.unsubscribe(queue)

        await ws.close(code=1000)
    except WebSocketDisconnect:
        return
    except Exception:  # noqa: BLE001
        logger.exception("websocket stream crashed for %s", scan_id)
        try:
            await ws.close(code=1011)
        except Exception:  # noqa: BLE001
            pass


# ── Helpers ────────────────────────────────────────────────────────────


def _load_report_file(path: str | None) -> dict[str, Any] | None:
    if not path or not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _derive_running_state(events: list[dict[str, Any]]):
    """Reconstruct current_stage / stages_completed / agents from the event log."""
    current_stage = None
    stages_completed: list[str] = []
    agents: dict[str, dict[str, Any]] = {}

    for ev in events:
        t = ev["type"]
        p = ev["payload"]
        if t == "stage.started":
            current_stage = p.get("stage")
        elif t == "stage.completed":
            name = p.get("stage")
            if name and name not in stages_completed:
                stages_completed.append(name)
            if current_stage == name:
                current_stage = None
        elif t == "agent.started":
            agents[p["agent"]] = {
                "name": p["agent"],
                "model": p.get("model"),
                "status": "running",
                "current": 0,
                "total": p.get("total_findings", 0),
            }
        elif t == "agent.progress":
            row = agents.setdefault(p["agent"], {"name": p["agent"], "status": "running"})
            row["current"] = p.get("current", row.get("current", 0))
            row["total"] = p.get("total", row.get("total", 0))
        elif t == "agent.completed":
            row = agents.setdefault(p["agent"], {"name": p["agent"]})
            row["status"] = "done"

    return current_stage, stages_completed, list(agents.values())
