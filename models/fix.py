"""
Code fix and verification data models for the Agentic SAST Pipeline.

Defines the structures for auto-generated code fixes and their subsequent
verification results, including patch application, Semgrep re-run, and
regression detection.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class CodeFix(BaseModel):
    """
    An auto-generated code fix for a specific vulnerability.

    Attributes:
        vulnerability_id: ID of the :class:`Vulnerability` this fix addresses.
        file_path: Path to the file that was modified.
        original_code: The original vulnerable code snippet.
        fixed_code: The proposed replacement code.
        unified_diff: Unified diff between original and fixed code.
        explanation: Human-readable explanation of the fix.
        remediation_strategy: High-level strategy used (e.g. input
            validation, parameterised query).
        generated_by: Identifier of the agent/model that produced the fix.
        generation_timestamp: UTC timestamp when the fix was generated.
    """

    model_config = ConfigDict(frozen=False)

    vulnerability_id: str
    file_path: str
    original_code: str
    fixed_code: str
    unified_diff: str
    explanation: str
    remediation_strategy: str
    generated_by: str
    generation_timestamp: datetime


class VerificationResult(BaseModel):
    """
    Result of verifying a generated code fix.

    Attributes:
        fix_id: Identifier for the fix attempt.
        vulnerability_id: ID of the vulnerability being fixed.
        patch_applied: Whether the patch was successfully applied.
        semgrep_rerun_passed: Whether Semgrep no longer flags the finding
            after the fix is applied.
        regressions_found: List of regression descriptions, if any.
        rollback_performed: Whether the fix was rolled back due to failure.
        details: Free-text details about the verification outcome.
        verification_timestamp: UTC timestamp when verification completed.
    """

    model_config = ConfigDict(frozen=False)

    fix_id: str
    vulnerability_id: str
    patch_applied: bool
    semgrep_rerun_passed: bool
    regressions_found: list[str]
    rollback_performed: bool
    details: str
    verification_timestamp: datetime
