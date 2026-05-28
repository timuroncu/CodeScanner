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
        for result in raw_results:
            try:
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
                    code_snippet=result.get("extra", {}).get("lines", ""),
                )
                findings.append(finding)
            except (KeyError, TypeError) as exc:
                logger.warning("Skipping malformed Semgrep result: %s", exc)
                continue

        # ── 6. Log summary ──────────────────────────────────────────
        severity_counts = Counter(f.severity.upper() for f in findings)
        logger.info(
            "Static analysis complete — %d findings: %s",
            len(findings),
            ", ".join(f"{sev}={cnt}" for sev, cnt in severity_counts.most_common()),
        )

        return findings
