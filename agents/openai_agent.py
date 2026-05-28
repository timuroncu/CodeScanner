"""
OpenAI-backed triage agent for the Agentic SAST Pipeline.

Uses the ``openai`` async client to send structured security-analysis
and fix-generation prompts to a GPT-class model and parses the
responses into pipeline data models.
"""

from __future__ import annotations

from datetime import datetime, timezone

import openai

from agents.base import BaseAgent
from config.settings import get_settings
from models.agent_response import AgentVerdict
from models.fix import CodeFix
from utils.logging import get_logger

logger = get_logger(__name__)


class OpenAIAgent(BaseAgent):
    """Concrete agent implementation backed by the OpenAI chat API.

    The agent uses ``openai.AsyncOpenAI`` for non-blocking requests and
    delegates prompt construction and response parsing to the helpers
    inherited from :class:`BaseAgent`.

    Attributes:
        client: The async OpenAI client instance.
    """

    def __init__(self) -> None:
        """Initialise the OpenAI agent from application settings.

        Reads ``OPENAI_API_KEY`` and ``OPENAI_MODEL`` from the global
        :func:`~config.settings.get_settings` singleton.
        """
        settings = get_settings()
        super().__init__(name="openai", model=settings.OPENAI_MODEL)
        self.client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        logger.info(
            "OpenAIAgent ready (model=%s)",
            self.model,
        )

    # ── Analysis ────────────────────────────────────────────────────────

    async def analyze_vulnerability(
        self, finding_data: dict, code_context: str
    ) -> AgentVerdict:
        """Analyse a vulnerability finding via the OpenAI API.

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
            openai.APIError: If all retry attempts are exhausted on a
                             non-transient API error.
        """
        logger.info(
            "[openai] Analysing finding '%s' in %s",
            finding_data.get("check_id", "?"),
            finding_data.get("path", "?"),
        )

        async def _call() -> AgentVerdict:
            prompt = self._build_analysis_prompt(finding_data, code_context)
            try:
                response = await self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "You are a world-class application security "
                                "expert specialising in static-analysis "
                                "triage.  You respond exclusively in JSON."
                            ),
                        },
                        {"role": "user", "content": prompt},
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.1,
                )
            except openai.RateLimitError as exc:
                logger.warning(
                    "[openai] Rate-limited during analysis: %s", exc
                )
                raise
            except openai.APIError as exc:
                logger.error("[openai] API error during analysis: %s", exc)
                raise

            raw_text = response.choices[0].message.content or ""
            logger.debug("[openai] Raw analysis response: %s", raw_text[:300])

            verdict = self._parse_verdict_response(raw_text)
            verdict.agent_name = "openai"
            return verdict

        return await self._retry_with_backoff(_call)

    # ── Fix generation ──────────────────────────────────────────────────

    async def generate_fix(
        self, finding_data: dict, code_context: str
    ) -> CodeFix:
        """Generate a code fix for a vulnerability via the OpenAI API.

        Args:
            finding_data: Dictionary representation of the finding.
            code_context: Surrounding source code for the finding.

        Returns:
            A :class:`CodeFix` parsed from the model response.

        Raises:
            openai.APIError: If all retry attempts are exhausted.
        """
        logger.info(
            "[openai] Generating fix for '%s' in %s",
            finding_data.get("check_id", "?"),
            finding_data.get("path", "?"),
        )

        async def _call() -> CodeFix:
            prompt = self._build_fix_prompt(finding_data, code_context)
            try:
                response = await self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "You are a senior secure-coding engineer.  "
                                "You respond exclusively in JSON."
                            ),
                        },
                        {"role": "user", "content": prompt},
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.1,
                )
            except openai.RateLimitError as exc:
                logger.warning(
                    "[openai] Rate-limited during fix generation: %s", exc
                )
                raise
            except openai.APIError as exc:
                logger.error(
                    "[openai] API error during fix generation: %s", exc
                )
                raise

            raw_text = response.choices[0].message.content or ""
            logger.debug("[openai] Raw fix response: %s", raw_text[:300])

            fix = self._parse_fix_response(raw_text, finding_data)
            return fix

        return await self._retry_with_backoff(_call)
