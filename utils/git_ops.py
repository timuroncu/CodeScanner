"""
GitPython wrapper for repository operations.

Handles URL validation, shallow cloning, metadata extraction, and
cleanup for the Agentic SAST Pipeline. Every public function includes
structured logging so pipeline runs are fully traceable.

Usage:
    from utils.git_ops import clone_repository, get_repo_metadata, cleanup_clone

    repo = clone_repository("https://github.com/owner/repo", "./clones/repo")
    meta = get_repo_metadata(repo, url, "./clones/repo")
    cleanup_clone("./clones/repo")
"""

from __future__ import annotations

import os
import re
import stat
import shutil
from pathlib import Path

from git import Repo, GitCommandError, InvalidGitRepositoryError

from utils.logging import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# URL helpers
# ---------------------------------------------------------------------------

_GITHUB_URL_RE = re.compile(
    r"^https://github\.com/[\w.\-]+/[\w.\-]+(\.git)?/?$"
)


def validate_github_url(url: str) -> bool:
    """Check whether *url* is a valid GitHub HTTPS repository URL.

    Accepted formats::

        https://github.com/owner/repo
        https://github.com/owner/repo.git
        https://github.com/owner/repo/

    Args:
        url: The URL string to validate.

    Returns:
        ``True`` if the URL matches the expected GitHub pattern.
    """
    is_valid = bool(_GITHUB_URL_RE.match(url.strip()))
    if not is_valid:
        logger.warning("URL failed validation: %s", url)
    return is_valid


def parse_repo_info(url: str) -> tuple[str, str]:
    """Extract the repository owner and name from a GitHub URL.

    Args:
        url: A GitHub repository URL
             (e.g. ``https://github.com/owner/repo.git``).

    Returns:
        A ``(owner, repo_name)`` tuple. The ``.git`` suffix is stripped
        from *repo_name* if present.

    Raises:
        ValueError: If the URL cannot be parsed into owner/repo components.

    Example::

        owner, name = parse_repo_info("https://github.com/acme/widget.git")
        # owner == "acme", name == "widget"
    """
    url = url.strip().rstrip("/")
    parts = url.split("/")

    if len(parts) < 5:
        raise ValueError(f"Cannot parse owner/repo from URL: {url}")

    owner = parts[-2]
    repo_name = parts[-1].removesuffix(".git")
    logger.debug("Parsed repo info — owner=%s, repo=%s", owner, repo_name)
    return owner, repo_name


# ---------------------------------------------------------------------------
# Clone / metadata / cleanup
# ---------------------------------------------------------------------------


def _rmtree_robust(path: Path | str) -> None:
    """Recursively remove a directory, clearing read-only flags on Windows if needed."""
    def remove_readonly(func, p, excinfo):
        try:
            os.chmod(p, stat.S_IWRITE)
            func(p)
        except Exception:
            pass

    target = Path(path)
    if target.exists():
        try:
            shutil.rmtree(target, onerror=remove_readonly)
        except Exception as exc:
            logger.warning("Failed to clean up directory %s: %s", target, exc)


def clone_repository(url: str, target_dir: str) -> Repo:
    """Perform a shallow clone (depth=1) of a GitHub repository.

    Args:
        url: HTTPS URL of the GitHub repository.
        target_dir: Local filesystem path where the repo will be cloned.

    Returns:
        A :class:`git.Repo` object pointing at the cloned repository.

    Raises:
        GitCommandError: If the ``git clone`` command fails (e.g. repo
            does not exist or network is unreachable).
        ValueError: If *url* fails validation.
    """
    if not validate_github_url(url):
        raise ValueError(f"Invalid GitHub URL: {url}")

    target = Path(target_dir)
    if target.exists():
        logger.info("Target directory already exists, removing: %s", target)
        _rmtree_robust(target)

    logger.info("Cloning [bold]%s[/bold] -> %s (depth=1)", url, target)
    try:
        repo = Repo.clone_from(
            url,
            str(target),
            depth=1,
            single_branch=True,
        )
        logger.info(
            "Clone complete — branch: %s, commit: %s",
            repo.active_branch.name,
            repo.head.commit.hexsha[:8],
        )
        return repo
    except GitCommandError as exc:
        logger.error("Git clone failed for %s: %s", url, exc)
        raise
    except Exception as exc:
        logger.error("Unexpected error during clone: %s", exc)
        raise


def get_repo_metadata(repo: Repo, url: str, clone_path: str) -> dict:
    """Extract useful metadata from a cloned repository.

    Args:
        repo: A :class:`git.Repo` instance for the cloned repository.
        url: The original remote URL used for cloning.
        clone_path: Filesystem path to the clone directory.

    Returns:
        A dictionary with keys:

        - ``url`` — the original clone URL
        - ``clone_path`` — absolute path to the local clone
        - ``branch`` — name of the active branch
        - ``commit_hash`` — full SHA-1 of HEAD
        - ``commit_short`` — abbreviated (8-char) SHA-1
        - ``commit_message`` — first line of the HEAD commit message
        - ``author`` — commit author string
    """
    try:
        head = repo.head.commit
        metadata = {
            "url": url,
            "clone_path": str(Path(clone_path).resolve()),
            "branch": repo.active_branch.name,
            "commit_hash": head.hexsha,
            "commit_short": head.hexsha[:8],
            "commit_message": head.message.strip().split("\n")[0],
            "author": str(head.author),
        }
        logger.debug("Repo metadata: %s", metadata)
        return metadata
    except (InvalidGitRepositoryError, TypeError) as exc:
        logger.error("Failed to read repo metadata: %s", exc)
        return {
            "url": url,
            "clone_path": str(Path(clone_path).resolve()),
            "branch": "unknown",
            "commit_hash": "unknown",
            "commit_short": "unknown",
            "commit_message": "unknown",
            "author": "unknown",
        }


def cleanup_clone(clone_path: str) -> None:
    """Safely remove a previously-cloned repository directory.

    If the directory does not exist or removal fails the function
    logs a warning but does **not** raise.

    Args:
        clone_path: Path to the cloned repository directory.
    """
    target = Path(clone_path)
    if not target.exists():
        logger.debug("Nothing to clean up — path does not exist: %s", target)
        return

    logger.info("Cleaning up clone directory: %s", target)
    try:
        _rmtree_robust(target)
        logger.info("Clone directory removed successfully")
    except OSError as exc:
        logger.warning("Could not fully remove %s: %s", target, exc)
