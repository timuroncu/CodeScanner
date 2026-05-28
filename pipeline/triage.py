"""
Stage 4+5: AI Triage and Consensus
Runs parallel AI evaluation to filter false positives and determine severity/confidence.
"""

import asyncio
import time
from typing import Any, Optional
from models.vulnerability import SemgrepFinding, Vulnerability, SeverityLevel, VulnerabilityStatus
from models.agent_response import VerdictType
from agents.consensus import ConsensusEngine
from config.settings import get_settings
from utils.logging import get_logger
from utils.chunking import build_code_context
from utils.progress import NoOpEmitter, ProgressEmitter
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskID

logger = get_logger(__name__)

class TriageStage:
    """Stage for triage and consensus resolution of security findings using multi-agent AI."""

    def __init__(self, emitter: Optional[ProgressEmitter] = None):
        self.settings = get_settings()
        self.emitter: ProgressEmitter = emitter or NoOpEmitter()
        self.consensus_engine = ConsensusEngine()
        
    async def run(self, findings: list[SemgrepFinding], code_contexts: dict[str, str]) -> list[dict[str, Any]]:
        """
        Runs triage on all findings that meet the severity threshold.
        
        Args:
            findings: List of Semgrep findings.
            code_contexts: Dictionary mapping file paths to their full text content.
            
        Returns:
            List of processed Vulnerability objects serialized as dictionaries.
        """
        logger.info(f"Starting AI Triage Stage. Total findings to triage: {len(findings)}")
        
        severity_threshold = SeverityLevel[self.settings.SEVERITY_THRESHOLD]
        severity_hierarchy = {
            SeverityLevel.INFO: 0,
            SeverityLevel.LOW: 1,
            SeverityLevel.MEDIUM: 2,
            SeverityLevel.HIGH: 3,
            SeverityLevel.CRITICAL: 4
        }
        threshold_val = severity_hierarchy.get(severity_threshold, 2)
        
        filtered_findings = []
        for f in findings:
            # Map Semgrep severity (WARNING, ERROR, INFO) to SeverityLevel
            semgrep_sev = f.severity.upper()
            mapped_sev = SeverityLevel.MEDIUM
            if semgrep_sev == "ERROR":
                mapped_sev = SeverityLevel.HIGH
            elif semgrep_sev == "INFO":
                mapped_sev = SeverityLevel.INFO
                
            # If finding metadata specifies higher severity, use that
            if "metadata" in f.metadata and "severity" in f.metadata:
                meta_sev = f.metadata["severity"].upper()
                if meta_sev in SeverityLevel.__members__:
                    mapped_sev = SeverityLevel[meta_sev]
                    
            if severity_hierarchy.get(mapped_sev, 2) >= threshold_val:
                filtered_findings.append((f, mapped_sev))
                
        logger.info(f"Filtered to {len(filtered_findings)} findings matching severity threshold >= {severity_threshold}")
        if not filtered_findings:
            return []

        # Announce active agents so the UI can render one progress row per agent.
        active_agents: list[tuple[str, str]] = []
        if self.settings.OPENAI_API_KEY:
            active_agents.append(("openai", self.settings.OPENAI_MODEL))
        if self.settings.ANTHROPIC_API_KEY:
            active_agents.append(("claude", self.settings.ANTHROPIC_MODEL))
        if self.settings.OPENROUTER_API_KEY:
            active_agents.append(("openrouter", self.settings.OPENROUTER_MODEL))

        agent_counters: dict[str, int] = {name: 0 for name, _ in active_agents}
        agent_started_at: dict[str, float] = {}
        total = len(filtered_findings)
        for name, model in active_agents:
            self.emitter.emit("agent.started", {"agent": name, "model": model, "total_findings": total})
            agent_started_at[name] = time.time()

        def _on_agent_done(agent_name: str) -> None:
            if agent_name not in agent_counters:
                return
            agent_counters[agent_name] += 1
            self.emitter.emit("agent.progress", {
                "agent": agent_name,
                "current": agent_counters[agent_name],
                "total": total,
            })

        results = []
        
        # We process findings using a Progress bar
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            transient=True
        ) as progress:
            task = progress.add_task("[cyan]Triaging vulnerabilities...", total=len(filtered_findings))
            
            # Semaphores for concurrent agents are handled inside ConsensusEngine,
            # but we can run the consensus evaluations concurrently up to settings.MAX_CONCURRENT_AGENTS
            semaphore = asyncio.Semaphore(self.settings.MAX_CONCURRENT_AGENTS)
            
            async def triage_finding(finding: SemgrepFinding, initial_severity: SeverityLevel) -> Optional[dict[str, Any]]:
                async with semaphore:
                    # Retrieve surrounding code context
                    file_content = code_contexts.get(finding.path, "")
                    code_ctx = build_code_context(
                        file_path=finding.path,
                        content=file_content,
                        vulnerability_line=finding.start_line,
                        context_lines=25
                    )
                    
                    finding_dict = finding.model_dump()
                    finding_dict["initial_severity"] = initial_severity.value
                    
                    try:
                        consensus_res = await self.consensus_engine.evaluate_vulnerability(
                            finding_dict, code_ctx, on_agent_done=_on_agent_done
                        )

                        # Interpret the verdict. A finding becomes UNCERTAIN
                        # when either the consensus is genuinely uncertain or
                        # the combined confidence falls below the configured
                        # threshold; UNCERTAIN findings are skipped by fix
                        # generation and excluded from the risk score.
                        if consensus_res.final_verdict == VerdictType.FALSE_POSITIVE:
                            status = VulnerabilityStatus.FALSE_POSITIVE
                        elif consensus_res.final_verdict == VerdictType.UNCERTAIN:
                            status = VulnerabilityStatus.UNCERTAIN
                        elif (
                            consensus_res.final_verdict == VerdictType.TRUE_POSITIVE
                            and consensus_res.combined_confidence < self.settings.CONFIDENCE_THRESHOLD
                        ):
                            logger.info(
                                f"Finding {finding.check_id} at {finding.path}:{finding.start_line} "
                                f"resolved as True Positive but confidence {consensus_res.combined_confidence}% "
                                f"is below threshold {self.settings.CONFIDENCE_THRESHOLD}%. Demoting to UNCERTAIN."
                            )
                            status = VulnerabilityStatus.UNCERTAIN
                        else:
                            status = VulnerabilityStatus.OPEN
                            
                        vuln = Vulnerability(
                            finding=finding,
                            status=status,
                            severity_level=consensus_res.suggested_severity,
                            confidence=consensus_res.combined_confidence,
                            triage_reasoning=consensus_res.aggregation_reasoning,
                            consensus=consensus_res
                        )
                        
                        return vuln.model_dump()
                    except Exception as e:
                        logger.error(f"Error triaging finding {finding.check_id} in {finding.path}: {e}", exc_info=True)
                        # Create fallback vulnerability
                        vuln = Vulnerability(
                            finding=finding,
                            status=VulnerabilityStatus.OPEN,
                            severity_level=initial_severity,
                            confidence=50,
                            triage_reasoning=f"AI triage failed due to exception: {str(e)}"
                        )
                        return vuln.model_dump()
                    finally:
                        progress.advance(task)
                        
            tasks = [triage_finding(f, sev) for f, sev in filtered_findings]
            results = await asyncio.gather(*tasks)
            
        # Log summary
        true_pos = sum(1 for v in results if v and v["status"] == VulnerabilityStatus.OPEN)
        uncertain = sum(1 for v in results if v and v["status"] == VulnerabilityStatus.UNCERTAIN)
        false_pos = sum(1 for v in results if v and v["status"] == VulnerabilityStatus.FALSE_POSITIVE)
        logger.info(
            f"AI Triage completed: {true_pos} True Positives, "
            f"{uncertain} Uncertain, {false_pos} False Positives detected."
        )

        # Emit per-agent completion with their counts (some agents may have hit fewer
        # findings if they raised exceptions; we report what we actually counted).
        for name, _model in active_agents:
            self.emitter.emit("agent.completed", {
                "agent": name,
                "processed": agent_counters[name],
                "duration_seconds": time.time() - agent_started_at[name],
            })
        self.emitter.emit("consensus.computed", {
            "vulnerabilities_count": len(results),
            "true_positives": true_pos,
            "false_positives": false_pos,
        })

        return [r for r in results if r is not None]
