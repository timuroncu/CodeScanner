"""
Models package for the Agentic SAST Pipeline.

Re-exports all public data models so consumers can write::

    from models import Vulnerability, SeverityLevel, PipelineReport
"""

from models.agent_response import AgentVerdict, ConsensusResult, VerdictType
from models.fix import CodeFix, VerificationResult
from models.report import PipelineReport, ScanSummary, StageTiming
from models.repository import FileNode, RepositoryContext, RepositoryMetadata
from models.vulnerability import (
    SemgrepFinding,
    SeverityLevel,
    Vulnerability,
    VulnerabilityStatus,
)

__all__ = [
    # repository
    "FileNode",
    "RepositoryMetadata",
    "RepositoryContext",
    # vulnerability
    "SeverityLevel",
    "VulnerabilityStatus",
    "SemgrepFinding",
    "Vulnerability",
    # agent_response
    "VerdictType",
    "AgentVerdict",
    "ConsensusResult",
    # fix
    "CodeFix",
    "VerificationResult",
    # report
    "ScanSummary",
    "StageTiming",
    "PipelineReport",
]

# Rebuild Vulnerability model to resolve circular references
Vulnerability.model_rebuild(_types_namespace={
    "ConsensusResult": ConsensusResult,
    "CodeFix": CodeFix
})

