"""
Abstract base agent for the Agentic SAST Pipeline.

Provides the foundational contract that every concrete LLM-backed triage
agent must fulfill, along with shared utilities:

- Exponential-backoff retry wrapper for transient API failures.
- Prompt builders that produce structured, security-focused analysis and
  fix-generation prompts.
- Response parsers that extract JSON payloads from LLM outputs and
  degrade gracefully when the model returns malformed text.
"""

from __future__ import annotations

import abc
import asyncio
import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from models.agent_response import AgentVerdict, VerdictType
from models.fix import CodeFix
from models.vulnerability import SeverityLevel
from utils.logging import get_logger

logger = get_logger(__name__)


class BaseAgent(abc.ABC):
    """Abstract base class for all LLM-backed security triage agents.

    Subclasses must implement :meth:`analyze_vulnerability` and
    :meth:`generate_fix` by calling the relevant vendor API and
    delegating prompt construction / response parsing to the helpers
    defined here.

    Attributes:
        name: Human-readable identifier for this agent instance.
        model: The specific model string passed to the vendor API.
    """

    def __init__(self, name: str, model: str) -> None:
        """Initialise the base agent.

        Args:
            name: A human-readable identifier (e.g. ``"openai"``).
            model: The model identifier to use for API calls
                   (e.g. ``"gpt-4.1-mini"``).
        """
        self.name = name
        self.model = model
        logger.info("Initialised agent '%s' with model '%s'", name, model)

    # ── Abstract interface ──────────────────────────────────────────────

    @abc.abstractmethod
    async def analyze_vulnerability(
        self, finding_data: dict, code_context: str
    ) -> AgentVerdict:
        """Analyse a single vulnerability finding and return a verdict.

        Args:
            finding_data: Dictionary representation of a
                :class:`~models.vulnerability.SemgrepFinding`.
            code_context: Surrounding source code for the finding.

        Returns:
            An :class:`AgentVerdict` with classification, confidence,
            reasoning, and severity recommendation.
        """

    @abc.abstractmethod
    async def generate_fix(
        self, finding_data: dict, code_context: str
    ) -> CodeFix:
        """Generate a minimal, secure code fix for the finding.

        Args:
            finding_data: Dictionary representation of the finding.
            code_context: Surrounding source code for the finding.

        Returns:
            A :class:`CodeFix` containing the patched code, unified
            diff, explanation, and remediation strategy.
        """

    # ── Retry helper ────────────────────────────────────────────────────

    async def _retry_with_backoff(
        self,
        coro_func,
        *args,
        max_retries: int = 3,
        base_delay: float = 1.0,
        **kwargs,
    ) -> Any:
        """Execute an async callable with exponential-backoff retries.

        On each failed attempt the delay doubles:
        ``base_delay * 2^attempt`` seconds.  All exception types are
        caught so that transient network / rate-limit errors do not
        immediately abort the pipeline.

        Args:
            coro_func: An async callable to invoke.
            *args: Positional arguments forwarded to *coro_func*.
            max_retries: Maximum number of retry attempts (default 3).
            base_delay: Initial delay in seconds before the first retry
                        (default 1.0).
            **kwargs: Keyword arguments forwarded to *coro_func*.

        Returns:
            The return value of *coro_func* on success.

        Raises:
            Exception: Re-raises the last exception if all retries are
                       exhausted.
        """
        last_exception: Optional[Exception] = None

        for attempt in range(max_retries):
            try:
                return await coro_func(*args, **kwargs)
            except Exception as exc:  # noqa: BLE001
                last_exception = exc
                delay = base_delay * (2 ** attempt)
                logger.warning(
                    "[%s] Attempt %d/%d failed: %s — retrying in %.1fs",
                    self.name,
                    attempt + 1,
                    max_retries,
                    exc,
                    delay,
                )
                await asyncio.sleep(delay)

        logger.error(
            "[%s] All %d retry attempts exhausted.", self.name, max_retries
        )
        raise last_exception  # type: ignore[misc]

    # ── Prompt builders ─────────────────────────────────────────────────

    def _build_analysis_prompt(
        self, finding_data: dict, code_context: str
    ) -> str:
        """Build a detailed, security-focused analysis prompt.

        The prompt instructs the LLM to evaluate the finding for true/
        false positive status, exploitability, realistic severity, and
        to return its assessment as a well-defined JSON object.

        Args:
            finding_data: Dictionary representation of the Semgrep
                          finding.
            code_context: Source code surrounding the finding.

        Returns:
            A fully-formed prompt string ready for the LLM.
        """
        return f"""\
You are an elite application security researcher performing a manual \
code review.  Analyse the following static-analysis finding and its \
surrounding source code.  Your goal is to determine whether this is a \
**true positive**, a **false positive**, or whether there is \
**insufficient information** to decide.

══════════════════════════════════════════════════════════════════════
STATIC ANALYSIS FINDING
══════════════════════════════════════════════════════════════════════
Rule ID       : {finding_data.get("check_id", "N/A")}
File          : {finding_data.get("path", "N/A")}
Lines         : {finding_data.get("start_line", "?")}–{finding_data.get("end_line", "?")}
Severity (raw): {finding_data.get("severity", "N/A")}
Message       : {finding_data.get("message", "N/A")}
Snippet       : {finding_data.get("code_snippet", "N/A")}

══════════════════════════════════════════════════════════════════════
SURROUNDING SOURCE CODE
══════════════════════════════════════════════════════════════════════
{code_context}

══════════════════════════════════════════════════════════════════════
INSTRUCTIONS
══════════════════════════════════════════════════════════════════════
Evaluate the following aspects carefully:

1. **True-positive assessment** – Is the flagged code actually \
vulnerable?  Consider data flow, sanitisation, encoding, framework \
protections, and whether user-controlled input can reach the sink.

2. **Exploitability** – If this is a true positive, describe a \
realistic exploit scenario.  How would an attacker leverage this \
vulnerability?  What prerequisites are needed?

3. **Severity calibration** – Considering exploitability, impact \
(confidentiality, integrity, availability), and the application \
context, what is the realistic severity?  Choose one of: CRITICAL, \
HIGH, MEDIUM, LOW, INFO.

4. **Confidence** – How confident are you in your verdict?  Provide \
a score from 0 to 100.

Return your response as a **JSON object** with exactly these keys:

{{
    "verdict": "TRUE_POSITIVE" | "FALSE_POSITIVE" | "UNCERTAIN",
    "confidence": <int 0–100>,
    "reasoning": "<detailed multi-sentence reasoning>",
    "exploit_scenario": "<description or null if not applicable>",
    "suggested_severity": "CRITICAL" | "HIGH" | "MEDIUM" | "LOW" | "INFO"
}}

Respond ONLY with the JSON object — no markdown fences, no preamble.
"""

    def _build_fix_prompt(
        self, finding_data: dict, code_context: str
    ) -> str:
        """Build a prompt that instructs the LLM to generate a code fix.

        The prompt asks for a minimal, functionality-preserving patch
        together with a unified diff, plain-English explanation, and
        high-level remediation strategy.

        Args:
            finding_data: Dictionary representation of the finding.
            code_context: Source code surrounding the finding.

        Returns:
            A fully-formed fix-generation prompt string.
        """
        return f"""\
You are a senior secure-coding engineer.  Generate a **minimal, \
secure fix** for the vulnerability described below.  The fix must \
preserve the original functionality while eliminating the security \
risk.

══════════════════════════════════════════════════════════════════════
VULNERABILITY DETAILS
══════════════════════════════════════════════════════════════════════
Rule ID : {finding_data.get("check_id", "N/A")}
File    : {finding_data.get("path", "N/A")}
Lines   : {finding_data.get("start_line", "?")}–{finding_data.get("end_line", "?")}
Severity: {finding_data.get("severity", "N/A")}
Message : {finding_data.get("message", "N/A")}
Snippet : {finding_data.get("code_snippet", "N/A")}

══════════════════════════════════════════════════════════════════════
SURROUNDING SOURCE CODE
══════════════════════════════════════════════════════════════════════
{code_context}

══════════════════════════════════════════════════════════════════════
INSTRUCTIONS
══════════════════════════════════════════════════════════════════════
1. **Generate the fixed code** – Replace only the vulnerable section. \
Keep the change as small as possible.
2. **Produce a unified diff** – Show the change as a standard \
unified diff (``--- a/file`` / ``+++ b/file`` format).
3. **Explain** what was changed and *why* the fix eliminates the \
vulnerability.
4. **Remediation strategy** – Provide a one-line label for the \
strategy used (e.g. "Parameterised query", "Input validation", \
"Output encoding", "Secure API replacement").

Return your response as a **JSON object** with exactly these keys:

{{
    "fixed_code": "<the corrected source code>",
    "unified_diff": "<unified diff>",
    "explanation": "<detailed explanation>",
    "remediation_strategy": "<strategy label>"
}}

Respond ONLY with the JSON object — no markdown fences, no preamble.
"""

    # ── Response parsers ────────────────────────────────────────────────

    @staticmethod
    def _repair_json(json_str: str) -> str:
        """Attempt to repair a truncated JSON string by closing open quotes and braces."""
        json_str = json_str.strip()
        if not json_str:
            return ""

        in_string = False
        escaped = False
        stack = []
        processed_chars = []

        for char in json_str:
            if in_string:
                if escaped:
                    escaped = False
                    processed_chars.append(char)
                elif char == "\\":
                    escaped = True
                    processed_chars.append(char)
                elif char == '"':
                    in_string = False
                    processed_chars.append(char)
                else:
                    processed_chars.append(char)
            else:
                if char == '"':
                    in_string = True
                    processed_chars.append(char)
                elif char in ("{", "["):
                    stack.append(char)
                    processed_chars.append(char)
                elif char in ("}", "]"):
                    if stack:
                        top = stack[-1]
                        if (char == "}" and top == "{") or (char == "]" and top == "["):
                            stack.pop()
                    processed_chars.append(char)
                else:
                    processed_chars.append(char)

        fixed_str = "".join(processed_chars)

        if in_string and escaped:
            fixed_str = fixed_str[:-1]

        if in_string:
            fixed_str += '"'

        fixed_str = fixed_str.rstrip()
        if fixed_str.endswith(":"):
            fixed_str = fixed_str[:-1].rstrip()
            if fixed_str.endswith('"'):
                quote_idx = -1
                for j in range(len(fixed_str) - 2, -1, -1):
                    if fixed_str[j] == '"':
                        bs_count = 0
                        for k in range(j - 1, -1, -1):
                            if fixed_str[k] == "\\":
                                bs_count += 1
                            else:
                                break
                        if bs_count % 2 == 0:
                            quote_idx = j
                            break
                if quote_idx != -1:
                    fixed_str = fixed_str[:quote_idx].rstrip()

        while stack:
            top = stack.pop()
            if top == "{":
                fixed_str = fixed_str.rstrip()
                if fixed_str.endswith(","):
                    fixed_str = fixed_str[:-1].rstrip()
                fixed_str += "}"
            elif top == "[":
                fixed_str = fixed_str.rstrip()
                if fixed_str.endswith(","):
                    fixed_str = fixed_str[:-1].rstrip()
                fixed_str += "]"

        return fixed_str

    @staticmethod
    def _extract_json(text: str) -> Optional[Dict[str, Any]]:
        """Try to extract a JSON object from *text*.

        Handles common LLM quirks: markdown code fences, leading prose,
        trailing commentary, and truncated/incomplete JSON.

        Args:
            text: Raw text returned by the LLM.

        Returns:
            A parsed dictionary, or ``None`` if extraction failed.
        """
        # Attempt direct parse first
        try:
            return json.loads(text.strip())
        except json.JSONDecodeError:
            pass

        # Strip markdown fences if fully matched (```json ... ``` or ``` ... ```)
        fenced = re.search(r"```(?:json)?\s*\n?(.*?)```", text, re.DOTALL)
        if fenced:
            text = fenced.group(1).strip()
        else:
            # If not fully matched, check if there is an unclosed code block start
            if text.startswith("```json"):
                text = text[7:].strip()
            elif text.startswith("```"):
                text = text[3:].strip()
            # Also clean up trailing code block marker if present
            if text.endswith("```"):
                text = text[:-3].strip()

        # Attempt parse after fence cleanup
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # Fallback 1: find the first { ... } block
        brace_match = re.search(r"\{.*\}", text, re.DOTALL)
        if brace_match:
            try:
                return json.loads(brace_match.group())
            except json.JSONDecodeError:
                pass

        # Fallback 2: Truncated JSON repair. Find the first '{' and repair from there.
        start_idx = text.find("{")
        if start_idx != -1:
            candidate = text[start_idx:]
            repaired = BaseAgent._repair_json(candidate)
            if repaired:
                try:
                    return json.loads(repaired)
                except json.JSONDecodeError:
                    pass

        return None

    def _parse_verdict_response(self, response_text: str) -> AgentVerdict:
        """Parse an LLM analysis response into an :class:`AgentVerdict`.

        If the JSON is malformed or missing required keys the method
        degrades gracefully, returning an ``UNCERTAIN`` verdict with
        low confidence rather than raising an exception.

        Args:
            response_text: Raw text returned by the LLM.

        Returns:
            A populated :class:`AgentVerdict`.
        """
        data = self._extract_json(response_text)

        if data is None:
            logger.warning(
                "[%s] Could not parse JSON from analysis response; "
                "falling back to UNCERTAIN.",
                self.name,
            )
            return AgentVerdict(
                agent_name=self.name,
                verdict=VerdictType.UNCERTAIN,
                confidence=0,
                reasoning=(
                    f"Failed to parse model response. Raw text: "
                    f"{response_text[:500]}"
                ),
                exploit_scenario=None,
                suggested_severity=SeverityLevel.MEDIUM,
                analysis_timestamp=datetime.now(timezone.utc),
            )

        # Map raw verdict string to enum (case-insensitive)
        raw_verdict = str(data.get("verdict", "UNCERTAIN")).upper().strip()
        try:
            verdict = VerdictType(raw_verdict)
        except ValueError:
            logger.warning(
                "[%s] Unknown verdict '%s'; defaulting to UNCERTAIN.",
                self.name,
                raw_verdict,
            )
            verdict = VerdictType.UNCERTAIN

        # Parse confidence
        try:
            confidence = int(data.get("confidence", 0))
            confidence = max(0, min(100, confidence))
        except (TypeError, ValueError):
            confidence = 0

        # Parse suggested severity
        raw_severity = str(
            data.get("suggested_severity", "MEDIUM")
        ).upper().strip()
        try:
            severity = SeverityLevel(raw_severity)
        except ValueError:
            severity = SeverityLevel.MEDIUM

        return AgentVerdict(
            agent_name=self.name,
            verdict=verdict,
            confidence=confidence,
            reasoning=str(data.get("reasoning", "No reasoning provided.")),
            exploit_scenario=data.get("exploit_scenario"),
            suggested_severity=severity,
            analysis_timestamp=datetime.now(timezone.utc),
        )

    def _parse_fix_response(
        self, response_text: str, finding_data: dict
    ) -> CodeFix:
        """Parse an LLM fix-generation response into a :class:`CodeFix`.

        Provides sensible defaults for any fields the model omits.

        Args:
            response_text: Raw text returned by the LLM.
            finding_data: The original finding dictionary (used to
                          populate metadata fields).

        Returns:
            A populated :class:`CodeFix`.
        """
        data = self._extract_json(response_text)

        if data is None:
            logger.warning(
                "[%s] Could not parse JSON from fix response; "
                "returning raw text as fixed_code.",
                self.name,
            )
            data = {}

        return CodeFix(
            vulnerability_id=str(finding_data.get("vulnerability_id", "")),
            file_path=str(finding_data.get("path", "")),
            original_code=str(finding_data.get("code_snippet", "")),
            fixed_code=str(data.get("fixed_code", response_text[:2000])),
            unified_diff=str(data.get("unified_diff", "")),
            explanation=str(
                data.get("explanation", "No explanation provided.")
            ),
            remediation_strategy=str(
                data.get("remediation_strategy", "Unknown")
            ),
            generated_by=self.name,
            generation_timestamp=datetime.now(timezone.utc),
        )
