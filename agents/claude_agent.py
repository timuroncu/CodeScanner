"""
Anthropic Claude-backed triage agent for the Agentic SAST Pipeline.

Uses the ``anthropic`` async client to send structured security-analysis
and fix-generation prompts to a Claude model and parses the responses
into pipeline data models.
"""

from __future__ import annotations

from datetime import datetime, timezone

import anthropic

from agents.base import BaseAgent
from config.settings import get_settings
from models.agent_response import AgentVerdict
from models.fix import CodeFix
from utils.logging import get_logger

logger = get_logger(__name__)


class ClaudeAgent(BaseAgent):
    """Concrete agent implementation backed by the Anthropic Messages API.

    The agent uses ``anthropic.AsyncAnthropic`` for non-blocking
    requests and delegates prompt construction and response parsing to
    the helpers inherited from :class:`BaseAgent`.

    Attributes:
        client: The async Anthropic client instance.
    """

    def __init__(self) -> None:
        """Initialise the Claude agent from application settings.

        Reads ``ANTHROPIC_API_KEY`` and ``ANTHROPIC_MODEL`` from the
        global :func:`~config.settings.get_settings` singleton.
        """
        settings = get_settings()
        super().__init__(name="claude", model=settings.ANTHROPIC_MODEL)
        self.client = anthropic.AsyncAnthropic(
            api_key=settings.ANTHROPIC_API_KEY
        )
        logger.info(
            "ClaudeAgent ready (model=%s)",
            self.model,
        )

    # ── Analysis ────────────────────────────────────────────────────────

    async def analyze_vulnerability(
        self, finding_data: dict, code_context: str
    ) -> AgentVerdict:
        """Analyse a vulnerability finding via the Anthropic API.

        Wraps the actual API call with exponential-backoff retries so
        that transient rate-limit and network errors are handled
        transparently.

        Args:
            finding_data: Dictionary representation of the Semgrep
                          finding.
            code_context: Surrounding source code for the finding.

        Returns:
            An :class:`AgentVerdict` parsed from the model response.

        Raises:
            anthropic.APIError: If all retry attempts are exhausted on
                                a non-transient API error.
        """
        logger.info(
            "[claude] Analysing finding '%s' in %s",
            finding_data.get("check_id", "?"),
            finding_data.get("path", "?"),
        )

        async def _call() -> AgentVerdict:
            prompt = self._build_analysis_prompt(finding_data, code_context)
            try:
                message = await self.client.messages.create(
                    model=self.model,
                    max_tokens=4096,
                    system=(
                        "You are a world-class application security expert "
                        "specialising in static-analysis triage.  You MUST "
                        "respond exclusively with a single JSON object — no "
                        "markdown fences, no commentary, no prose."
                    ),
                    messages=[
                        {"role": "user", "content": prompt},
                    ],
                )
            except anthropic.RateLimitError as exc:
                logger.warning(
                    "[claude] Rate-limited during analysis: %s", exc
                )
                raise
            except anthropic.APIError as exc:
                logger.error("[claude] API error during analysis: %s", exc)
                raise

            raw_text = message.content[0].text if message.content else ""
            logger.debug("[claude] Raw analysis response: %s", raw_text[:300])

            verdict = self._parse_verdict_response(raw_text)
            verdict.agent_name = "claude"
            return verdict

        return await self._retry_with_backoff(_call)

    # ── Fix generation ──────────────────────────────────────────────────

    async def generate_fix(
        self, finding_data: dict, code_context: str
    ) -> CodeFix:
        """Generate a code fix for a vulnerability via the Anthropic API.

        Args:
            finding_data: Dictionary representation of the finding.
            code_context: Surrounding source code for the finding.

        Returns:
            A :class:`CodeFix` parsed from the model response.

        Raises:
            anthropic.APIError: If all retry attempts are exhausted.
        """
        logger.info(
            "[claude] Generating fix for '%s' in %s",
            finding_data.get("check_id", "?"),
            finding_data.get("path", "?"),
        )

        async def _call() -> CodeFix:
            prompt = self._build_fix_prompt(finding_data, code_context)
            try:
                message = await self.client.messages.create(
                    model=self.model,
                    max_tokens=4096,
                    system=(
                        "You are a senior secure-coding engineer.  You MUST "
                        "respond exclusively with a single JSON object — no "
                        "markdown fences, no commentary, no prose."
                    ),
                    messages=[
                        {"role": "user", "content": prompt},
                    ],
                )
            except anthropic.RateLimitError as exc:
                logger.warning(
                    "[claude] Rate-limited during fix generation: %s", exc
                )
                raise
            except anthropic.APIError as exc:
                logger.error(
                    "[claude] API error during fix generation: %s", exc
                )
                raise

            raw_text = message.content[0].text if message.content else ""
            logger.debug("[claude] Raw fix response: %s", raw_text[:300])

            fix = self._parse_fix_response(raw_text, finding_data)
            return fix

        return await self._retry_with_backoff(_call)
