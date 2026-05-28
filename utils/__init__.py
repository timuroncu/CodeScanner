"""
utils — shared utilities for the Agentic SAST Pipeline.

Re-exports the most commonly used functions and objects so that
consumers can write concise imports::

    from utils import setup_logging, get_logger, console
    from utils import clone_repository, cleanup_clone
    from utils import build_file_tree, read_file_safe
    from utils import chunk_code, build_code_context
"""

# Logging -------------------------------------------------------------------
from utils.logging import setup_logging, get_logger, console  # noqa: F401

# Git operations ------------------------------------------------------------
from utils.git_ops import (  # noqa: F401
    validate_github_url,
    parse_repo_info,
    clone_repository,
    get_repo_metadata,
    cleanup_clone,
)

# File utilities ------------------------------------------------------------
from utils.file_utils import (  # noqa: F401
    IGNORE_PATTERNS,
    BINARY_EXTENSIONS,
    LANGUAGE_MAP,
    should_ignore,
    detect_language,
    build_file_tree,
    detect_languages,
    read_file_safe,
)

# Code chunking -------------------------------------------------------------
from utils.chunking import (  # noqa: F401
    estimate_tokens,
    chunk_code,
    extract_imports,
    extract_functions,
    build_code_context,
)

__all__ = [
    # logging
    "setup_logging",
    "get_logger",
    "console",
    # git_ops
    "validate_github_url",
    "parse_repo_info",
    "clone_repository",
    "get_repo_metadata",
    "cleanup_clone",
    # file_utils
    "IGNORE_PATTERNS",
    "BINARY_EXTENSIONS",
    "LANGUAGE_MAP",
    "should_ignore",
    "detect_language",
    "build_file_tree",
    "detect_languages",
    "read_file_safe",
    # chunking
    "estimate_tokens",
    "chunk_code",
    "extract_imports",
    "extract_functions",
    "build_code_context",
]
