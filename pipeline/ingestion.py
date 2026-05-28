"""
Stage 1 — Repository Ingestion.

Validates a GitHub URL, performs a shallow clone, extracts metadata,
builds a file tree, detects languages, and returns a fully-populated
:class:`~models.repository.RepositoryContext` for downstream stages.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from config.settings import get_settings
from models.repository import FileNode, RepositoryContext, RepositoryMetadata
from utils.file_utils import build_file_tree, detect_languages
from utils.git_ops import clone_repository, get_repo_metadata, parse_repo_info, validate_github_url
from utils.logging import console, get_logger

logger = get_logger(__name__)


class IngestionStage:
    """Clone and catalogue a GitHub repository for security analysis.

    This is the first stage of the pipeline. It produces a
    :class:`RepositoryContext` that every subsequent stage depends on.

    Typical usage::

        stage = IngestionStage()
        context = await stage.run("https://github.com/owner/repo")
    """

    def __init__(self) -> None:
        self.settings = get_settings()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def run(self, repo_url: str) -> RepositoryContext:
        """Ingest a repository and return its context.

        Args:
            repo_url: HTTPS GitHub URL to clone.

        Returns:
            A :class:`RepositoryContext` with metadata, file tree, and
            detected languages.

        Raises:
            ValueError: If the URL is invalid or cannot be parsed.
            git.GitCommandError: If the clone operation fails.
        """
        logger.info("Starting repository ingestion for: %s", repo_url)

        # ── 1. Validate URL ─────────────────────────────────────────
        with console.status("[bold green]Validating GitHub URL…"):
            if not validate_github_url(repo_url):
                raise ValueError(
                    f"Invalid GitHub URL: {repo_url}. "
                    "Expected format: https://github.com/owner/repo"
                )
            logger.info("URL validated successfully")

        # ── 2. Parse owner / repo name ──────────────────────────────
        with console.status("[bold green]Parsing repository info…"):
            owner, repo_name = parse_repo_info(repo_url)
            logger.info("Repository: %s/%s", owner, repo_name)

        # ── 3. Determine clone target ───────────────────────────────
        clone_target = Path(self.settings.TEMP_DIR) / repo_name
        logger.info("Clone target: %s", clone_target)

        # ── 4. Clone ────────────────────────────────────────────────
        with console.status("[bold green]Cloning repository…"):
            try:
                repo = clone_repository(repo_url, str(clone_target))
                logger.info("Repository cloned successfully")
            except Exception as exc:
                logger.error("Clone failed: %s", exc)
                raise

        # ── 5. Extract metadata ─────────────────────────────────────
        with console.status("[bold green]Extracting repository metadata…"):
            raw_meta = get_repo_metadata(repo, repo_url, str(clone_target))
            logger.info(
                "Metadata extracted — branch=%s, commit=%s",
                raw_meta.get("branch", "?"),
                raw_meta.get("commit_short", "?"),
            )

        # ── 6. Build file tree ──────────────────────────────────────
        with console.status("[bold green]Building file tree…"):
            raw_tree = build_file_tree(
                str(clone_target),
                max_files=self.settings.MAX_FILES,
                max_file_size_kb=self.settings.MAX_FILE_SIZE_KB,
            )
            logger.info("File tree built — %d files discovered", len(raw_tree))

        # ── 7. Detect languages ─────────────────────────────────────
        with console.status("[bold green]Detecting languages…"):
            language_stats = detect_languages(raw_tree)
            detected_langs = list(language_stats.keys())
            logger.info("Languages detected: %s", ", ".join(detected_langs) or "none")

        # ── 8. Build domain models ──────────────────────────────────
        file_nodes = [
            FileNode(
                path=entry["path"],
                language=entry.get("language"),
                size_bytes=entry["size_bytes"],
                is_analyzable=entry.get("is_analyzable", False),
            )
            for entry in raw_tree
        ]

        metadata = RepositoryMetadata(
            url=repo_url,
            name=repo_name,
            owner=owner,
            branch=raw_meta.get("branch", "unknown"),
            commit_hash=raw_meta.get("commit_hash", "unknown"),
            clone_path=raw_meta.get("clone_path", str(clone_target.resolve())),
            languages=language_stats,
            file_count=len(file_nodes),
            clone_timestamp=datetime.now(timezone.utc),
        )

        context = RepositoryContext(
            metadata=metadata,
            file_tree=file_nodes,
            detected_languages=detected_langs,
        )

        logger.info(
            "Ingestion complete — %d files, %d languages",
            len(file_nodes),
            len(detected_langs),
        )
        return context
