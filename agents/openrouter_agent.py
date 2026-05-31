"""
OpenRouter-backed triage agent for the Agentic SAST Pipeline.

Uses the ``openai`` async client configured for the OpenRouter endpoint
to send structured analysis and fix-generation prompts.
"""

from __future__ import annotations

import asyncio
import openai

from agents.base import BaseAgent
from config.settings import get_settings
from models.agent_response import AgentVerdict
from models.fix import CodeFix
from utils.logging import get_logger

logger = get_logger(__name__)


class OpenRouterAgent(BaseAgent):
    """Concrete agent implementation backed by the OpenRouter API.

    Uses ``openai.AsyncOpenAI`` with a custom base URL.
    """

    def __init__(self) -> None:
        """Initialise the OpenRouter agent from application settings.

        Reads ``OPENROUTER_API_KEY`` and ``OPENROUTER_MODEL`` from the settings.
        """
        settings = get_settings()
        super().__init__(name="openrouter", model=settings.OPENROUTER_MODEL)
        self.client = openai.AsyncOpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=settings.OPENROUTER_API_KEY,
            max_retries=0,
        )
        self.concurrency_semaphore = asyncio.Semaphore(2)
        logger.info(
            "OpenRouterAgent ready (model=%s)",
            self.model,
        )

    # ── Analysis ────────────────────────────────────────────────────────

    async def analyze_vulnerability(
        self, finding_data: dict, code_context: str
    ) -> AgentVerdict:
        """Analyse a vulnerability finding via the OpenRouter API."""
        logger.info(
            "[openrouter] Analysing finding '%s' in %s",
            finding_data.get("check_id", "?"),
            finding_data.get("path", "?"),
        )

        async def _call() -> AgentVerdict:
            async with self.concurrency_semaphore:
                prompt = self._build_analysis_prompt(finding_data, code_context)
                try:
                    # Note: we intentionally do NOT pass
                    # response_format={"type": "json_object"}. That is
                    # OpenAI's strict JSON-mode and is unreliable on most
                    # community models served via OpenRouter (notably the
                    # free `openai/gpt-oss-20b:free`) — when the model
                    # cannot honour the constraint the router returns 200
                    # OK with an empty `content`, which then fails the
                    # parser. The user prompt already mandates JSON-only
                    # output and BaseAgent._extract_json tolerates fences,
                    # so this fallback path is sufficient.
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
                        temperature=0.1,
                        max_tokens=1000,
                        extra_headers={
                            "HTTP-Referer": "http://localhost:3000",
                            "X-OpenRouter-Title": "Local Sandbox Tester",
                        },
                    )
                except openai.RateLimitError as exc:
                    logger.warning(
                        "[openrouter] Rate-limited during analysis: %s", exc
                    )
                    raise
                except openai.APIError as exc:
                    logger.error("[openrouter] API error during analysis: %s", exc)
                    raise

                raw_text = response.choices[0].message.content or ""
                logger.debug("[openrouter] Raw analysis response: %s", raw_text[:300])

                verdict = self._parse_verdict_response(raw_text)
                verdict.agent_name = "openrouter"
                return verdict

        return await self._retry_with_backoff(_call, max_retries=5, base_delay=3.0)

    # ── Fix generation ──────────────────────────────────────────────────

    async def generate_fix(
        self, finding_data: dict, code_context: str
    ) -> CodeFix:
        """Generate a code fix for a vulnerability via the OpenRouter API."""
        logger.info(
            "[openrouter] Generating fix for '%s' in %s",
            finding_data.get("check_id", "?"),
            finding_data.get("path", "?"),
        )

        async def _call() -> CodeFix:
            async with self.concurrency_semaphore:
                prompt = self._build_fix_prompt(finding_data, code_context)
                try:
                    # See analyze_vulnerability above for why
                    # response_format is omitted on this provider.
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
                        temperature=0.1,
                        max_tokens=1000,
                        extra_headers={
                            "HTTP-Referer": "http://localhost:3000",
                            "X-OpenRouter-Title": "Local Sandbox Tester",
                        },
                    )
                except openai.RateLimitError as exc:
                    logger.warning(
                        "[openrouter] Rate-limited during fix generation: %s", exc
                    )
                    raise
                except openai.APIError as exc:
                    logger.error(
                        "[openrouter] API error during fix generation: %s", exc
                    )
                    raise

                raw_text = response.choices[0].message.content or ""
                logger.debug("[openrouter] Raw fix response: %s", raw_text[:300])

                fix = self._parse_fix_response(raw_text, finding_data)
                return fix

        return await self._retry_with_backoff(_call, max_retries=5, base_delay=3.0)
