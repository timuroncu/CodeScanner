"""
Stage 3 — Static Analysis (Semgrep).

Runs the Semgrep SAST engine against the cloned repository and converts
its JSON output into a list of :class:`~models.vulnerability.SemgrepFinding`
objects for downstream triage.
"""

from __future__ import annotations

import asyncio
import json
import shutil
from collections import Counter

from config.settings import get_settings
from models.vulnerability import SemgrepFinding
from utils.logging import console, get_logger

logger = get_logger(__name__)

# Markers Semgrep uses in the "lines" field when the snippet is unavailable —
# typically because the triggering rule is a paid/Pro rule and the snippet
# is paywalled.
_EMPTY_SNIPPET_MARKERS = ("requires login",)


def _read_file_slice(path: str, start_line: int, end_line: int, context: int = 2) -> str:
    """Read *path* and return the lines spanning ``start_line..end_line``
    inclusive, padded with up to *context* lines on either side.

    Lines are 1-indexed. Returns an empty string on any I/O failure or
    if the file is binary; the caller treats that as "no enrichment
    available" and keeps the original snippet.
    """
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            all_lines = fh.readlines()
    except (OSError, ValueError):
        return ""

    if not all_lines:
        return ""

    lo = max(0, start_line - 1 - context)
    hi = min(len(all_lines), end_line + context)
    return "".join(all_lines[lo:hi]).rstrip("\n")


def _needs_enrichment(snippet: str) -> bool:
    """Whether *snippet* is empty/whitespace or one of Semgrep's
    'snippet unavailable' placeholders."""
    if not snippet or not snippet.strip():
        return True
    lowered = snippet.lower()
    return any(marker in lowered for marker in _EMPTY_SNIPPET_MARKERS)


class StaticAnalysisStage:
    """Execute Semgrep and collect raw findings.

    Typical usage::

        stage = StaticAnalysisStage()
        findings = await stage.run("/path/to/cloned/repo")
    """

    def __init__(self) -> None:
        self.settings = get_settings()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def run(self, repo_path: str) -> list[SemgrepFinding]:
        """Run Semgrep on *repo_path* and return parsed findings.

        Args:
            repo_path: Absolute path to the cloned repository.

        Returns:
            A list of :class:`SemgrepFinding` instances.

        Raises:
            RuntimeError: If Semgrep is not installed.
        """
        logger.info("Starting static analysis on: %s", repo_path)

        # ── 1. Check Semgrep availability ───────────────────────────
        if shutil.which("semgrep") is None:
            raise RuntimeError(
                "Semgrep is not installed or not on PATH. "
                "Install it with: pip install semgrep  (or see https://semgrep.dev/docs/getting-started/)"
            )

        # ── 2. Build command ────────────────────────────────────────
        cmd = [
            "semgrep",
            "scan",
            "--config", "auto",
            "--json",
            "--quiet",
            repo_path,
        ]
        logger.info("Semgrep command: %s", " ".join(cmd))

        # ── 3. Run Semgrep ──────────────────────────────────────────
        with console.status("[bold green]Running Semgrep scan…"):
            try:
                process = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=self.settings.SEMGREP_TIMEOUT,
                )
            except asyncio.TimeoutError:
                logger.warning(
                    "Semgrep timed out after %d seconds — returning empty results",
                    self.settings.SEMGREP_TIMEOUT,
                )
                # Attempt to kill the lingering process
                try:
                    process.kill()  # type: ignore[union-attr]
                except Exception:
                    pass
                return []
            except FileNotFoundError:
                raise RuntimeError(
                    "Semgrep binary not found. Ensure it is installed and on PATH."
                )

        # Log stderr for diagnostics (semgrep writes progress there)
        if stderr:
            stderr_text = stderr.decode(errors="replace").strip()
            if stderr_text:
                logger.debug("Semgrep stderr:\n%s", stderr_text[:2000])

        # Semgrep exits with code 1 when findings exist — that is normal
        if process.returncode not in (0, 1):
            logger.warning(
                "Semgrep exited with code %d — attempting to parse output anyway",
                process.returncode,
            )

        # ── 4. Parse JSON output ────────────────────────────────────
        try:
            output = json.loads(stdout.decode(errors="replace"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            logger.error("Failed to parse Semgrep JSON output: %s", exc)
            return []

        raw_results = output.get("results", [])
        if not raw_results:
            logger.info("Semgrep returned 0 findings")
            return []

        # ── 5. Convert to SemgrepFinding models ────────────────────
        findings: list[SemgrepFinding] = []
        enriched_count = 0
        for result in raw_results:
            try:
                raw_snippet = result.get("extra", {}).get("lines", "")

                # Recover snippet from disk when Semgrep paywalled the rule
                # (returns "requires login") or returned an empty block, so
                # the triage agents get real context instead of a placeholder.
                if _needs_enrichment(raw_snippet):
                    recovered = _read_file_slice(
                        result["path"],
                        result["start"]["line"],
                        result["end"]["line"],
                    )
                    if recovered:
                        raw_snippet = recovered
                        enriched_count += 1

                finding = SemgrepFinding(
                    check_id=result["check_id"],
                    path=result["path"],
                    start_line=result["start"]["line"],
                    end_line=result["end"]["line"],
                    start_col=result["start"]["col"],
                    end_col=result["end"]["col"],
                    message=result.get("extra", {}).get("message", ""),
                    severity=result.get("extra", {}).get("severity", "WARNING"),
                    metadata=result.get("extra", {}).get("metadata", {}),
                    code_snippet=raw_snippet,
                )
                findings.append(finding)
            except (KeyError, TypeError) as exc:
                logger.warning("Skipping malformed Semgrep result: %s", exc)
                continue

        if enriched_count:
            logger.info(
                "Recovered code snippet from disk for %d findings "
                "(Semgrep returned a placeholder)",
                enriched_count,
            )

        # ── 6. Log summary ──────────────────────────────────────────
        severity_counts = Counter(f.severity.upper() for f in findings)
        logger.info(
            "Static analysis complete — %d findings: %s",
            len(findings),
            ", ".join(f"{sev}={cnt}" for sev, cnt in severity_counts.most_common()),
        )

        return findings
