"""
Stage 6: Fix Generation
Uses the AI consensus engine to generate secure code patches and unified diffs.
"""

import asyncio
from typing import Any, Optional
from models.vulnerability import VulnerabilityStatus
from models.fix import CodeFix
from agents.consensus import ConsensusEngine
from config.settings import get_settings
from utils.logging import get_logger
from utils.chunking import build_code_context
from utils.progress import NoOpEmitter, ProgressEmitter
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn

logger = get_logger(__name__)

class FixGenerationStage:
    """Stage for generating security patches for validated vulnerabilities."""

    def __init__(self, emitter: Optional[ProgressEmitter] = None):
        self.settings = get_settings()
        self.emitter: ProgressEmitter = emitter or NoOpEmitter()
        self.consensus_engine = ConsensusEngine()
        
    async def run(self, vulnerabilities: list[dict[str, Any]], code_contexts: dict[str, str]) -> list[dict[str, Any]]:
        """
        Generates patches for all OPEN vulnerabilities.
        
        Args:
            vulnerabilities: List of Vulnerability dictionaries.
            code_contexts: Dictionary mapping file paths to their full text content.
            
        Returns:
            List of generated CodeFix objects serialized as dictionaries.
        """
        if not self.settings.ENABLE_AUTO_FIX:
            logger.info("Auto-fix is disabled in settings. Skipping Fix Generation Stage.")
            return []
            
        # Target only OPEN vulnerabilities (verified or uncertain true positives, not false positives)
        targets = [v for v in vulnerabilities if v["status"] == VulnerabilityStatus.OPEN]
        
        if not targets:
            logger.info("No open vulnerabilities requiring patches found. Skipping Fix Generation Stage.")
            return []
            
        logger.info(f"Starting Fix Generation Stage. Generating patches for {len(targets)} vulnerabilities.")
        fixes = []
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            transient=True
        ) as progress:
            task = progress.add_task("[cyan]Generating secure fixes...", total=len(targets))
            
            semaphore = asyncio.Semaphore(self.settings.MAX_CONCURRENT_AGENTS)
            
            async def generate_fix(vuln: dict[str, Any]) -> Optional[dict[str, Any]]:
                async with semaphore:
                    finding = vuln["finding"]
                    path = finding["path"]
                    content = code_contexts.get(path, "")

                    code_ctx = build_code_context(
                        file_path=path,
                        content=content,
                        vulnerability_line=finding["start_line"],
                        context_lines=30
                    )

                    self.emitter.emit("fix.generating", {"vulnerability_id": vuln["id"], "file_path": path})
                    try:
                        logger.info(f"Requesting fix for {finding['check_id']} in {path}")
                        fix_res = await self.consensus_engine.generate_consensus_fix(finding, code_ctx)

                        if fix_res:
                            fix_res.vulnerability_id = vuln["id"]
                            fix_res.file_path = path
                            self.emitter.emit("fix.generated", {"vulnerability_id": vuln["id"]})
                            return fix_res.model_dump()
                        else:
                            logger.warning(f"Failed to generate fix for {finding['check_id']} in {path}")
                            return None
                    except Exception as e:
                        logger.error(f"Error generating fix for {finding['check_id']} in {path}: {e}", exc_info=True)
                        return None
                    finally:
                        progress.advance(task)
                        
            tasks = [generate_fix(v) for v in targets]
            results = await asyncio.gather(*tasks)
            fixes = [r for r in results if r is not None]
            
        logger.info(f"Fix Generation completed. Generated {len(fixes)} secure patches.")
        return fixes
