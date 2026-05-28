"""
Pipeline package for the Agentic SAST Pipeline.

Re-exports the orchestrator and all individual pipeline stages so
consumers can write::

    from pipeline import PipelineOrchestrator
    from pipeline import IngestionStage, StaticAnalysisStage
"""

from pipeline.ingestion import IngestionStage
from pipeline.preprocessing import PreprocessingStage
from pipeline.static_analysis import StaticAnalysisStage
from pipeline.triage import TriageStage
from pipeline.fix_generation import FixGenerationStage
from pipeline.verification import VerificationStage
from pipeline.reporting import ReportingStage
from pipeline.orchestrator import PipelineOrchestrator

__all__ = [
    "PipelineOrchestrator",
    "IngestionStage",
    "PreprocessingStage",
    "StaticAnalysisStage",
    "TriageStage",
    "FixGenerationStage",
    "VerificationStage",
    "ReportingStage",
]
