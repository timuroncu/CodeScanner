"""
Multi-agent consensus engine for the Agentic SAST Pipeline.

Orchestrates parallel vulnerability analysis across the OpenAI and
Claude agents, merges their verdicts into a single
:class:`~models.agent_response.ConsensusResult`, and provides
fault-tolerant fix generation with automatic fallback.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Callable, Optional

from agents.claude_agent import ClaudeAgent
from agents.openai_agent import OpenAIAgent
from agents.openrouter_agent import OpenRouterAgent
from config.settings import get_settings
from models.agent_response import AgentVerdict, ConsensusResult, VerdictType
from models.fix import CodeFix
from models.vulnerability import SeverityLevel
from utils.logging import get_logger

logger = get_logger(__name__)


class ConsensusEngine:
    """Orchestrates multi-agent triage and produces a consensus verdict.

    Both the OpenAI and Claude agents are queried in parallel (bounded
    by a concurrency semaphore).  Their individual verdicts are then
    reconciled into a single :class:`ConsensusResult` that downstream
    stages can rely on.

    Attributes:
        openai_agent: The OpenAI-backed triage agent.
        claude_agent: The Anthropic-backed triage agent.
        semaphore: :class:`asyncio.Semaphore` limiting how many
                   concurrent agent calls can be in flight.
    """

    def __init__(self) -> None:
        """Initialise the consensus engine.

        Creates agent instances and configures the concurrency
        semaphore from ``MAX_CONCURRENT_AGENTS`` in the application
        settings.
        """
        settings = get_settings()
        self.openai_agent = OpenAIAgent()
        self.claude_agent = ClaudeAgent()
        self.openrouter_agent = OpenRouterAgent()
        self.semaphore = asyncio.Semaphore(settings.MAX_CONCURRENT_AGENTS)
        logger.info(
            "ConsensusEngine initialised (max_concurrent=%d)",
            settings.MAX_CONCURRENT_AGENTS,
        )

    # ── Public API ──────────────────────────────────────────────────────

    async def evaluate_vulnerability(
        self,
        finding_data: dict,
        code_context: str,
        on_agent_done: Optional[Callable[[str], None]] = None,
    ) -> ConsensusResult:
        """Run all agents in parallel and merge their verdicts.

        If one or more agents fail, the engine falls back to the verdicts of
        the remaining agents. If all agents fail, an ``UNCERTAIN`` result
        with zero confidence is returned.

        Args:
            finding_data: Dictionary representation of the Semgrep finding.
            code_context: Surrounding source code for the finding.
            on_agent_done: Optional callback invoked with the agent name as
                soon as that agent's analysis returns (success or failure).
                Used by the WebSocket runner to emit per-agent progress.

        Returns:
            A :class:`ConsensusResult` combining the agents' outputs.
        """
        logger.info(
            "Evaluating finding '%s' with consensus engine",
            finding_data.get("check_id", "?"),
        )

        async def _guarded_call(agent, name: str) -> AgentVerdict:
            async with self.semaphore:
                logger.debug("Semaphore acquired for %s", name)
                try:
                    return await agent.analyze_vulnerability(
                        finding_data, code_context
                    )
                finally:
                    if on_agent_done is not None:
                        try:
                            on_agent_done(name)
                        except Exception:  # noqa: BLE001
                            logger.debug("on_agent_done callback raised for %s", name, exc_info=True)

        results = await asyncio.gather(
            _guarded_call(self.openai_agent, "openai"),
            _guarded_call(self.claude_agent, "claude"),
            _guarded_call(self.openrouter_agent, "openrouter"),
            return_exceptions=True,
        )

        # Log failures and collect successful AgentVerdicts
        successful_verdicts: list[AgentVerdict] = []
        agent_names = ["openai", "claude", "openrouter"]
        for res, name in zip(results, agent_names):
            if isinstance(res, AgentVerdict):
                successful_verdicts.append(res)
            else:
                logger.error(
                    "%s agent failed: %s",
                    name.capitalize(),
                    res,
                )

        severity_str = finding_data.get("initial_severity", "MEDIUM")
        try:
            initial_severity = SeverityLevel(severity_str)
        except ValueError:
            initial_severity = SeverityLevel.MEDIUM

        return self._aggregate_verdicts(successful_verdicts, initial_severity)

    async def generate_consensus_fix(
        self, finding_data: dict, code_context: str
    ) -> Optional[CodeFix]:
        """Generate a code fix, preferring OpenAI with Claude and OpenRouter fallback.

        Args:
            finding_data: Dictionary representation of the finding.
            code_context: Surrounding source code for the finding.

        Returns:
            A :class:`CodeFix` on success, or ``None`` if all agents fail.
        """
        logger.info(
            "Generating consensus fix for '%s'",
            finding_data.get("check_id", "?"),
        )

        # Try OpenAI first (primary)
        try:
            fix = await self.openai_agent.generate_fix(
                finding_data, code_context
            )
            logger.info("Fix generated successfully by OpenAI agent.")
            return fix
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "OpenAI fix generation failed (%s); falling back to Claude.",
                exc,
            )

        # Fallback to Claude
        try:
            fix = await self.claude_agent.generate_fix(
                finding_data, code_context
            )
            logger.info("Fix generated successfully by Claude agent (fallback).")
            return fix
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Claude fix generation also failed (%s); falling back to OpenRouter.",
                exc,
            )

        # Fallback to OpenRouter
        try:
            fix = await self.openrouter_agent.generate_fix(
                finding_data, code_context
            )
            logger.info("Fix generated successfully by OpenRouter agent (fallback).")
            return fix
        except Exception as exc:  # noqa: BLE001
            logger.error(
                "OpenRouter fix generation also failed (%s); no fix available.",
                exc,
            )
            return None

    # ── Private helpers ─────────────────────────────────────────────────

    def _aggregate_verdicts(
        self, verdicts: list[AgentVerdict], initial_severity: SeverityLevel
    ) -> ConsensusResult:
        """Aggregate a list of successful agent verdicts using N-way voting rules."""
        if not verdicts:
            logger.warning("All agents failed — returning UNCERTAIN consensus.")
            return ConsensusResult(
                final_verdict=VerdictType.UNCERTAIN,
                suggested_severity=initial_severity,
                combined_confidence=0,
                agent_verdicts={},
                aggregation_reasoning="All configured triage agents failed to analyze finding.",
                is_unanimous=False,
                consensus_timestamp=datetime.now(timezone.utc),
            )

        # Build map of agent verdicts
        agent_verdicts = {v.agent_name: v for v in verdicts}

        if len(verdicts) == 1:
            # Single-agent fallback
            v = verdicts[0]
            reduced_confidence = max(0, int(v.confidence * 0.8))
            logger.warning(
                "Only %s succeeded — using single-agent verdict (confidence=%d -> %d)",
                v.agent_name,
                v.confidence,
                reduced_confidence,
            )
            return ConsensusResult(
                final_verdict=v.verdict,
                suggested_severity=v.suggested_severity,
                combined_confidence=reduced_confidence,
                agent_verdicts=agent_verdicts,
                aggregation_reasoning=(
                    f"Only the {v.agent_name} agent returned a result.  "
                    f"Confidence reduced from {v.confidence} to "
                    f"{reduced_confidence} to account for single-agent bias."
                ),
                is_unanimous=True,
                consensus_timestamp=datetime.now(timezone.utc),
            )

        # Count verdicts to find consensus majority
        from collections import Counter
        counts = Counter(v.verdict for v in verdicts)
        majority_verdict, count = counts.most_common(1)[0]

        # Case 1: Unanimous agreement
        if count == len(verdicts):
            combined_confidence = sum(v.confidence for v in verdicts) // len(verdicts)
            best_agent = max(verdicts, key=lambda x: x.confidence)
            reasoning = (
                f"Unanimous agreement on {majority_verdict.value} across all {len(verdicts)} agents.  "
                + ", ".join(f"{v.agent_name} confidence: {v.confidence}%" for v in verdicts)
                + f".  Combined (averaged) confidence: {combined_confidence}%."
            )
            logger.info(
                "Unanimous consensus: %s (confidence=%d)",
                majority_verdict.value,
                combined_confidence,
            )
            return ConsensusResult(
                final_verdict=majority_verdict,
                suggested_severity=best_agent.suggested_severity,
                combined_confidence=combined_confidence,
                agent_verdicts=agent_verdicts,
                aggregation_reasoning=reasoning,
                is_unanimous=True,
                consensus_timestamp=datetime.now(timezone.utc),
            )

        # Case 2: Majority agreement (e.g. 2 out of 3 agree)
        if count > len(verdicts) / 2:
            agreeing = [v for v in verdicts if v.verdict == majority_verdict]
            disagreeing = [v for v in verdicts if v.verdict != majority_verdict]
            avg_conf = sum(v.confidence for v in agreeing) // len(agreeing)
            combined_confidence = int(avg_conf * 0.85)
            best_agreeing = max(agreeing, key=lambda x: x.confidence)
            
            reasoning = (
                f"Majority consensus on {majority_verdict.value} ({count}/{len(verdicts)} agents).  "
                f"Agreeing agents: " + ", ".join(f"{v.agent_name} ({v.confidence}%)" for v in agreeing) + ".  "
                f"Dissenting agents: " + ", ".join(f"{v.agent_name} ({v.verdict.value}, {v.confidence}%)" for v in disagreeing) + ".  "
                f"Confidence scaled down to {combined_confidence}% due to disagreement."
            )
            logger.warning(
                "Majority consensus: choosing %s (confidence=%d)",
                majority_verdict.value,
                combined_confidence,
            )
            return ConsensusResult(
                final_verdict=majority_verdict,
                suggested_severity=best_agreeing.suggested_severity,
                combined_confidence=combined_confidence,
                agent_verdicts=agent_verdicts,
                aggregation_reasoning=reasoning,
                is_unanimous=False,
                consensus_timestamp=datetime.now(timezone.utc),
            )

        # Case 3: Complete tie-break / no majority (e.g. 1 vs 1 vs 1)
        best_agent = max(verdicts, key=lambda x: x.confidence)
        combined_confidence = int(best_agent.confidence * 0.5)
        reasoning = (
            f"Complete disagreement with no majority. Choosing {best_agent.agent_name}'s verdict "
            f"({best_agent.verdict.value}) as it has the highest confidence ({best_agent.confidence}%).  "
            f"Confidence scaled down to {combined_confidence}% due to lack of consensus."
        )
        logger.warning(
            "Consensus tie-break: choosing %s's verdict %s (confidence=%d -> %d)",
            best_agent.agent_name,
            best_agent.verdict.value,
            best_agent.confidence,
            combined_confidence,
        )
        return ConsensusResult(
            final_verdict=best_agent.verdict,
            suggested_severity=best_agent.suggested_severity,
            combined_confidence=combined_confidence,
            agent_verdicts=agent_verdicts,
            aggregation_reasoning=reasoning,
            is_unanimous=False,
            consensus_timestamp=datetime.now(timezone.utc),
        )
