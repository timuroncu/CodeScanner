"""
Master Pipeline Orchestrator
Coordinates all 8 pipeline stages, measures execution times, compiles results, and handles errors.
"""

import time
import shutil
from datetime import datetime
from typing import Optional
from config.settings import get_settings
from models.report import PipelineReport, ScanSummary, StageTiming
from models.repository import RepositoryContext
from models.vulnerability import VulnerabilityStatus
from utils.logging import get_logger, console
from utils.git_ops import cleanup_clone
from utils.progress import NoOpEmitter, ProgressEmitter

# Import Pipeline Stages
from pipeline.ingestion import IngestionStage
from pipeline.preprocessing import PreprocessingStage
from pipeline.static_analysis import StaticAnalysisStage
from pipeline.triage import TriageStage
from pipeline.fix_generation import FixGenerationStage
from pipeline.verification import VerificationStage
from pipeline.reporting import ReportingStage

logger = get_logger(__name__)

class PipelineOrchestrator:
    """Orchestrates the running of the Agentic SAST Pipeline."""

    def __init__(self, emitter: Optional[ProgressEmitter] = None):
        self.settings = get_settings()
        self.emitter: ProgressEmitter = emitter or NoOpEmitter()
        self.ingestion = IngestionStage()
        self.preprocessing = PreprocessingStage()
        self.static_analysis = StaticAnalysisStage()
        self.triage = TriageStage(emitter=self.emitter)
        self.fix_generation = FixGenerationStage(emitter=self.emitter)
        self.verification = VerificationStage(emitter=self.emitter)
        self.reporting = ReportingStage()
        
    def _print_banner(self):
        """Prints a stylish application banner to the terminal."""
        banner_text = (
            "[bold cyan]"
            "========================================================================\n"
            "   ___                    _   _        ____    _     ____  _____ \n"
            "  / _ \\  __ _  ___  _ __ | |_(_) ___  / ___|  / \\   / ___||_   _|\n"
            " | |_| |/ _` |/ _ \\| '_ \\| __| |/ __| \\___ \\ / _ \\  \\___ \\  | |  \n"
            " |  _  | (_| |  __/| | | | |_| | (__   ___) / ___ \\  ___) | | |  \n"
            " |_| |_|\\__, |\\___||_| |_|\\__|_|\\___| |____/_/   \\_\\|____/  |_|  \n"
            "        |___/                                                    \n"
            "========================================================================\n"
            "             AI-POWERED STATIC APPLICATION SECURITY TESTING\n"
            "========================================================================\n"
            "[/bold cyan]"
        )
        console.print(banner_text)
        
    async def run(self, repo_url: str) -> PipelineReport:
        """
        Runs the full 8-stage pipeline for a given repository.
        
        Args:
            repo_url: URL to the GitHub repository.
            
        Returns:
            The compiled PipelineReport.
        """
        start_time = time.time()
        self._print_banner()
        self.emitter.emit("scan.started", {"repo_url": repo_url})

        stages_timings = []
        repo_ctx: Optional[RepositoryContext] = None
        findings = []
        preprocessed_data = {}
        vulnerabilities = []
        fixes = []
        verification_results = []

        def _stage_done(name: str, started: float, status: str) -> None:
            duration = time.time() - started
            stages_timings.append(StageTiming(stage_name=name, duration_seconds=duration, status=status))
            self.emitter.emit("stage.completed", {"stage": name, "duration_seconds": duration, "status": status})

        # --- Stage 1: Ingestion ---
        logger.info("Executing Ingestion Stage...")
        self.emitter.emit("stage.started", {"stage": "Ingestion"})
        s1_start = time.time()
        try:
            repo_ctx = await self.ingestion.run(repo_url)
            _stage_done("Ingestion", s1_start, "SUCCESS")
        except Exception as e:
            logger.error(f"Ingestion Stage failed: {e}", exc_info=True)
            _stage_done("Ingestion", s1_start, "FAILED")
            self.emitter.emit("scan.failed", {"stage": "Ingestion", "error": str(e)})
            raise RuntimeError(f"Pipeline execution aborted: Ingestion failed. Details: {e}")

        # --- Stage 2: Preprocessing ---
        logger.info("Executing Preprocessing Stage...")
        self.emitter.emit("stage.started", {"stage": "Preprocessing"})
        s2_start = time.time()
        try:
            preprocessed_data = await self.preprocessing.run(repo_ctx)
            _stage_done("Preprocessing", s2_start, "SUCCESS")
        except Exception as e:
            logger.error(f"Preprocessing Stage failed: {e}", exc_info=True)
            _stage_done("Preprocessing", s2_start, "FAILED")

        # --- Stage 3: Static Analysis ---
        logger.info("Executing Static Analysis Stage...")
        self.emitter.emit("stage.started", {"stage": "Static Analysis"})
        s3_start = time.time()
        try:
            findings = await self.static_analysis.run(repo_ctx.metadata.clone_path)
            _stage_done("Static Analysis", s3_start, "SUCCESS")
        except Exception as e:
            logger.error(f"Static Analysis Stage failed: {e}", exc_info=True)
            _stage_done("Static Analysis", s3_start, "FAILED")
            self.emitter.emit("scan.failed", {"stage": "Static Analysis", "error": str(e)})
            raise RuntimeError(f"Pipeline execution aborted: Static Analysis failed. Details: {e}")

        # --- Stage 4+5: AI Triage & Consensus ---
        logger.info("Executing AI Triage & Consensus Stage...")
        self.emitter.emit("stage.started", {"stage": "AI Triage"})
        s4_start = time.time()
        try:
            if findings:
                vulnerabilities = await self.triage.run(findings, preprocessed_data.get("code_contexts", {}))
                _stage_done("AI Triage", s4_start, "SUCCESS")
            else:
                logger.info("No findings found. Skipping Triage.")
                stages_timings.append(StageTiming(stage_name="AI Triage", duration_seconds=0.0, status="SKIPPED"))
                self.emitter.emit("stage.completed", {"stage": "AI Triage", "duration_seconds": 0.0, "status": "SKIPPED"})
        except Exception as e:
            logger.error(f"AI Triage & Consensus Stage failed: {e}", exc_info=True)
            _stage_done("AI Triage", s4_start, "FAILED")

        # --- Stage 6: Fix Generation ---
        logger.info("Executing Fix Generation Stage...")
        self.emitter.emit("stage.started", {"stage": "Fix Generation"})
        s6_start = time.time()
        try:
            open_vulns = [v for v in vulnerabilities if v.get("status") == VulnerabilityStatus.OPEN]
            if open_vulns and self.settings.ENABLE_AUTO_FIX:
                fixes = await self.fix_generation.run(vulnerabilities, preprocessed_data.get("code_contexts", {}))
                _stage_done("Fix Generation", s6_start, "SUCCESS")
            else:
                logger.info("No open vulnerabilities or auto-fix disabled. Skipping Fix Generation.")
                stages_timings.append(StageTiming(stage_name="Fix Generation", duration_seconds=0.0, status="SKIPPED"))
                self.emitter.emit("stage.completed", {"stage": "Fix Generation", "duration_seconds": 0.0, "status": "SKIPPED"})
        except Exception as e:
            logger.error(f"Fix Generation Stage failed: {e}", exc_info=True)
            _stage_done("Fix Generation", s6_start, "FAILED")

        # --- Stage 7: Verification ---
        logger.info("Executing Verification Stage...")
        self.emitter.emit("stage.started", {"stage": "Verification"})
        s7_start = time.time()
        try:
            if fixes and self.settings.ENABLE_VERIFICATION:
                verification_results = await self.verification.run(fixes, repo_ctx.metadata.clone_path)
                
                # Update status of vulnerabilities based on verification.
                # We distinguish three outcomes:
                #   - semgrep_rerun_passed       → VERIFIED   (proved fixed)
                #   - patch couldn't auto-apply  → FIXED      (proposal exists, untested)
                #   - patch applied but semgrep still triggers → REGRESSION (verified failure)
                for ver in verification_results:
                    for v in vulnerabilities:
                        if v.get("id") == ver.get("vulnerability_id"):
                            if ver.get("semgrep_rerun_passed"):
                                v["status"] = VulnerabilityStatus.VERIFIED
                            elif not ver.get("patch_applied"):
                                v["status"] = VulnerabilityStatus.FIXED
                            else:
                                v["status"] = VulnerabilityStatus.REGRESSION

                _stage_done("Verification", s7_start, "SUCCESS")
            else:
                logger.info("No fixes generated or verification disabled. Skipping Verification.")
                stages_timings.append(StageTiming(stage_name="Verification", duration_seconds=0.0, status="SKIPPED"))
                self.emitter.emit("stage.completed", {"stage": "Verification", "duration_seconds": 0.0, "status": "SKIPPED"})
        except Exception as e:
            logger.error(f"Verification Stage failed: {e}", exc_info=True)
            _stage_done("Verification", s7_start, "FAILED")
            
        # Compile Scan Summary Statistics
        duration = time.time() - start_time
        total_findings = len(findings)

        true_positives = sum(
            1 for v in vulnerabilities
            if v.get("status") in (VulnerabilityStatus.OPEN, VulnerabilityStatus.VERIFIED, VulnerabilityStatus.REGRESSION)
        )
        false_positives = sum(1 for v in vulnerabilities if v.get("status") == VulnerabilityStatus.FALSE_POSITIVE)
        uncertain = sum(1 for v in vulnerabilities if v.get("status") == VulnerabilityStatus.UNCERTAIN)

        fixes_gen = len(fixes)
        fixes_ver = sum(1 for vr in verification_results if vr.get("semgrep_rerun_passed"))
        fixes_fail = sum(1 for vr in verification_results if not vr.get("semgrep_rerun_passed"))

        # Calculate Risk Score: weighted by severity of confirmed true positives.
        # UNCERTAIN and FALSE_POSITIVE findings are excluded so the score
        # reflects only what the consensus engine is confident about.
        # CRITICAL = 4 points, HIGH = 3, MEDIUM = 2, LOW = 1, INFO = 0
        severity_points = {"CRITICAL": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1, "INFO": 0}
        EXCLUDE_FROM_RISK = {VulnerabilityStatus.FALSE_POSITIVE, VulnerabilityStatus.UNCERTAIN}
        total_points = 0
        for v in vulnerabilities:
            if v.get("status") not in EXCLUDE_FROM_RISK:
                sev = v.get("severity_level", "MEDIUM")
                total_points += severity_points.get(sev, 2)
                
        # Risk score bounded between 0 and 10
        raw_risk = (total_points * 1.5)
        risk_score = min(max(raw_risk, 0.0), 10.0) if total_findings > 0 else 0.0
        
        summary = ScanSummary(
            total_findings=total_findings,
            true_positives=true_positives,
            false_positives=false_positives,
            uncertain=uncertain,
            fixes_generated=fixes_gen,
            fixes_verified=fixes_ver,
            fixes_failed=fixes_fail,
            risk_score=risk_score,
            scan_duration_seconds=duration
        )
        
        # Assemble Final Pipeline Report
        report = PipelineReport(
            repository=repo_ctx.metadata,
            scan_timestamp=datetime.now(),
            stages=stages_timings,
            vulnerabilities=vulnerabilities,
            false_positives=[v for v in vulnerabilities if v.get("status") == VulnerabilityStatus.FALSE_POSITIVE],
            fixes=fixes,
            verification_results=verification_results,
            summary=summary
        )
        
        # --- Stage 8: Reporting ---
        logger.info("Executing Reporting Stage...")
        self.emitter.emit("stage.started", {"stage": "Reporting"})
        s8_start = time.time()
        try:
            await self.reporting.run(report)
            _stage_done("Reporting", s8_start, "SUCCESS")
        except Exception as e:
            logger.error(f"Reporting Stage failed: {e}", exc_info=True)
            _stage_done("Reporting", s8_start, "FAILED")

        # Clean up temp clone workspace
        if repo_ctx and repo_ctx.metadata.clone_path:
            logger.info("Cleaning up temporary workspace clone...")
            cleanup_clone(repo_ctx.metadata.clone_path)

        console.print(f"\n[bold green]Scan Pipeline completed in {duration:.2f} seconds![/]")
        self.emitter.emit("scan.completed", {
            "summary": summary.model_dump(),
            "risk_score": summary.risk_score,
            "duration_seconds": duration,
        })

        return report
