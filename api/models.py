"""
Request and response models for the dashboard API.
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class ScanOptions(BaseModel):
    enable_auto_fix: bool = True
    enable_verification: bool = True
    confidence_threshold: int = Field(default=75, ge=0, le=100)


class CreateScanRequest(BaseModel):
    repo_url: str
    options: ScanOptions = Field(default_factory=ScanOptions)


class CreateScanResponse(BaseModel):
    scan_id: str
    status: str
    created_at: str


class ScanListItem(BaseModel):
    id: str
    repo_url: str
    repo_name: str
    status: str
    started_at: str
    completed_at: Optional[str] = None
    duration_seconds: Optional[float] = None
    risk_score: Optional[float] = None
    total_findings: Optional[int] = None
    true_positives: Optional[int] = None


class ScanListResponse(BaseModel):
    scans: list[ScanListItem]


class ScanDetailResponse(BaseModel):
    id: str
    status: str
    # Populated when status == "done": the full PipelineReport dict
    report: Optional[dict[str, Any]] = None
    # Populated when status == "running"
    current_stage: Optional[str] = None
    stages_completed: Optional[list[str]] = None
    agents: Optional[list[dict[str, Any]]] = None
    # Populated when status == "failed"
    error: Optional[str] = None
    # Always present: replayable event log
    events: list[dict[str, Any]] = Field(default_factory=list)
