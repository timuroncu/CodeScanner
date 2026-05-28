"""
Pipeline report data models for the Agentic SAST Pipeline.

Defines the scan summary, per-stage timing information, and the top-level
pipeline report that aggregates all results for serialisation and export.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from models.repository import RepositoryMetadata


class ScanSummary(BaseModel):
    """
    High-level summary statistics for a completed scan.

    Attributes:
        total_findings: Total number of Semgrep findings processed.
        true_positives: Findings confirmed as true positives.
        false_positives: Findings classified as false positives.
        uncertain: Findings that could not be conclusively classified.
        fixes_generated: Number of auto-generated code fixes.
        fixes_verified: Fixes that passed verification.
        fixes_failed: Fixes that failed verification or caused regressions.
        risk_score: Normalised risk score for the repository (0.0–10.0).
        scan_duration_seconds: Wall-clock time for the entire scan.
    """

    model_config = ConfigDict(frozen=False)

    total_findings: int
    true_positives: int
    false_positives: int
    uncertain: int
    fixes_generated: int
    fixes_verified: int
    fixes_failed: int
    risk_score: float = Field(ge=0.0, le=10.0)
    scan_duration_seconds: float


class StageTiming(BaseModel):
    """
    Timing and status information for a single pipeline stage.

    Attributes:
        stage_name: Human-readable name of the pipeline stage.
        duration_seconds: How long the stage took to execute.
        status: Final status of the stage (e.g. ``completed``, ``failed``).
    """

    model_config = ConfigDict(frozen=False)

    stage_name: str
    duration_seconds: float
    status: str


class PipelineReport(BaseModel):
    """
    Top-level report produced at the end of a pipeline run.

    Aggregates repository metadata, stage timings, vulnerability details,
    fix information, and a summary into a single serialisable document.

    Attributes:
        repository: Metadata of the scanned repository.
        scan_timestamp: UTC timestamp when the scan started.
        pipeline_version: Semantic version of the pipeline.
        stages: Per-stage timing and status records.
        vulnerabilities: List of vulnerability records (as dicts to avoid
            circular imports).
        false_positives: List of false-positive records.
        fixes: List of generated fix records.
        verification_results: List of verification outcome records.
        summary: Aggregated scan summary statistics.
    """

    model_config = ConfigDict(frozen=False)

    repository: RepositoryMetadata
    scan_timestamp: datetime
    pipeline_version: str = "1.0.0"
    stages: list[StageTiming]
    vulnerabilities: list[dict]
    false_positives: list[dict]
    fixes: list[dict]
    verification_results: list[dict]
    summary: ScanSummary

    def to_json(self) -> str:
        """Serialise the report to a pretty-printed JSON string."""
        return self.model_dump_json(indent=2)

    def to_dict(self) -> dict:
        """Convert the report to a plain Python dictionary."""
        return self.model_dump()
