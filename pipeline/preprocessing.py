"""
Stage 2 — Code Pre-processing.

Filters the repository file tree to analyzable source files, reads their
contents into memory, and builds a ``code_contexts`` mapping that
downstream stages (triage, fix generation) consume.
"""

from __future__ import annotations

from pathlib import Path

from config.settings import get_settings
from models.repository import RepositoryContext
from utils.file_utils import read_file_safe
from utils.logging import console, get_logger

logger = get_logger(__name__)


class PreprocessingStage:
    """Read and prepare source files for analysis.

    Produces a dictionary of file paths → content strings and summary
    statistics about how many files were processed or skipped.

    Typical usage::

        stage = PreprocessingStage()
        result = await stage.run(context)
        code_contexts = result["code_contexts"]
    """

    def __init__(self) -> None:
        self.settings = get_settings()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def run(self, context: RepositoryContext) -> dict:
        """Pre-process the repository for downstream analysis.

        Args:
            context: The :class:`RepositoryContext` produced by the
                ingestion stage.

        Returns:
            A dict with keys:

            - ``files`` — list of dicts (``path``, ``language``,
              ``size_bytes``) for each successfully read file.
            - ``total_analyzed`` — number of files whose content was read.
            - ``skipped`` — number of files that were not analyzable or
              could not be read.
            - ``code_contexts`` — ``{relative_path: content_string}``
              mapping.
        """
        logger.info("Starting preprocessing for %s", context.metadata.name)

        clone_root = Path(context.metadata.clone_path)
        analyzable_nodes = [n for n in context.file_tree if n.is_analyzable]
        skipped_not_analyzable = len(context.file_tree) - len(analyzable_nodes)

        logger.info(
            "%d analyzable files out of %d total (%d skipped as non-analyzable)",
            len(analyzable_nodes),
            len(context.file_tree),
            skipped_not_analyzable,
        )

        code_contexts: dict[str, str] = {}
        file_infos: list[dict] = []
        read_failures = 0

        with console.status("[bold green]Reading source files…"):
            for node in analyzable_nodes:
                abs_path = clone_root / node.path
                content = read_file_safe(str(abs_path), max_size_kb=self.settings.MAX_FILE_SIZE_KB)

                if content is None:
                    read_failures += 1
                    logger.debug("Could not read file: %s", node.path)
                    continue

                code_contexts[node.path] = content
                file_infos.append(
                    {
                        "path": node.path,
                        "language": node.language,
                        "size_bytes": node.size_bytes,
                    }
                )

        total_analyzed = len(file_infos)
        total_skipped = skipped_not_analyzable + read_failures

        logger.info(
            "Preprocessing complete — %d files read, %d skipped "
            "(%d non-analyzable, %d read failures)",
            total_analyzed,
            total_skipped,
            skipped_not_analyzable,
            read_failures,
        )

        return {
            "files": file_infos,
            "total_analyzed": total_analyzed,
            "skipped": total_skipped,
            "code_contexts": code_contexts,
        }
