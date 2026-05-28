"""
File filtering, language detection, and directory-tree builder.

Provides the logic for walking a repository checkout, filtering out
noise (binary blobs, vendor directories, build artefacts), and building
a structured file tree that downstream pipeline stages can iterate over.

Usage:
    from utils.file_utils import build_file_tree, detect_languages, read_file_safe

    tree = build_file_tree("./clones/repo", max_files=500, max_file_size_kb=300)
    langs = detect_languages(tree)
    content = read_file_safe("./clones/repo/src/main.py")
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from utils.logging import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

IGNORE_PATTERNS: list[str] = [
    "node_modules",
    "dist",
    "build",
    ".git",
    "__pycache__",
    "vendor",
    ".venv",
    "venv",
    ".env",
    ".idea",
    ".vscode",
    ".DS_Store",
]

BINARY_EXTENSIONS: list[str] = [
    ".exe", ".dll", ".so", ".dylib", ".bin", ".dat",
    ".db", ".sqlite",
    ".png", ".jpg", ".jpeg", ".gif", ".ico", ".svg",
    ".woff", ".woff2", ".ttf", ".eot",
    ".mp3", ".mp4", ".avi", ".mov",
    ".pdf",
    ".zip", ".tar", ".gz", ".rar", ".7z",
    ".pyc", ".pyo", ".class", ".o", ".obj",
]

LANGUAGE_MAP: dict[str, str] = {
    ".py": "Python",
    ".js": "JavaScript",
    ".jsx": "JSX",
    ".ts": "TypeScript",
    ".tsx": "TSX",
    ".java": "Java",
    ".c": "C",
    ".cpp": "C++",
    ".cc": "C++",
    ".cxx": "C++",
    ".h": "C/C++ Header",
    ".hpp": "C++ Header",
    ".cs": "C#",
    ".go": "Go",
    ".rs": "Rust",
    ".rb": "Ruby",
    ".php": "PHP",
    ".swift": "Swift",
    ".kt": "Kotlin",
    ".kts": "Kotlin Script",
    ".scala": "Scala",
    ".m": "Objective-C",
    ".mm": "Objective-C++",
    ".r": "R",
    ".R": "R",
    ".lua": "Lua",
    ".pl": "Perl",
    ".pm": "Perl",
    ".sh": "Shell",
    ".bash": "Bash",
    ".zsh": "Zsh",
    ".ps1": "PowerShell",
    ".sql": "SQL",
    ".html": "HTML",
    ".htm": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".sass": "Sass",
    ".less": "Less",
    ".xml": "XML",
    ".json": "JSON",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".toml": "TOML",
    ".ini": "INI",
    ".cfg": "Config",
    ".md": "Markdown",
    ".rst": "reStructuredText",
    ".dart": "Dart",
    ".ex": "Elixir",
    ".exs": "Elixir",
    ".erl": "Erlang",
    ".hrl": "Erlang",
    ".hs": "Haskell",
    ".ml": "OCaml",
    ".mli": "OCaml",
    ".fs": "F#",
    ".fsx": "F#",
    ".v": "Verilog",
    ".vhd": "VHDL",
    ".tf": "Terraform",
    ".proto": "Protobuf",
    ".sol": "Solidity",
    ".vue": "Vue",
    ".svelte": "Svelte",
    ".dockerfile": "Dockerfile",
    ".tf": "Terraform",
    ".hcl": "HCL",
    ".zig": "Zig",
    ".nim": "Nim",
    ".jl": "Julia",
    ".groovy": "Groovy",
    ".gradle": "Gradle",
    ".cmake": "CMake",
    ".makefile": "Makefile",
}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def should_ignore(path: Path, ignore_patterns: list[str] | None = None) -> bool:
    """Determine whether *path* should be excluded from analysis.

    A path is ignored when **any** of its components matches one of the
    *ignore_patterns* (case-sensitive, exact part match).

    Args:
        path: The :class:`~pathlib.Path` to check.
        ignore_patterns: Override list of patterns. Falls back to
            :data:`IGNORE_PATTERNS` when ``None``.

    Returns:
        ``True`` if the path should be skipped.
    """
    patterns = ignore_patterns or IGNORE_PATTERNS
    parts = path.parts
    return any(pattern in parts for pattern in patterns)


def detect_language(file_path: Path) -> Optional[str]:
    """Detect the programming language of a file based on its extension.

    Special-cases files named ``Dockerfile``, ``Makefile``, and
    ``CMakeLists.txt``.

    Args:
        file_path: Path to the source file.

    Returns:
        A human-readable language name, or ``None`` if the extension
        is not recognised.
    """
    name_lower = file_path.name.lower()

    # Handle well-known extensionless filenames
    if name_lower == "dockerfile":
        return "Dockerfile"
    if name_lower == "makefile":
        return "Makefile"
    if name_lower == "cmakelists.txt":
        return "CMake"

    suffix = file_path.suffix.lower()
    return LANGUAGE_MAP.get(suffix)


# ---------------------------------------------------------------------------
# Tree builder
# ---------------------------------------------------------------------------


def build_file_tree(
    repo_path: str,
    max_files: int = 500,
    max_file_size_kb: int = 300,
) -> list[dict]:
    """Walk *repo_path* and build a filtered list of analysable files.

    The walker skips directories/files matching :data:`IGNORE_PATTERNS`,
    binary extensions listed in :data:`BINARY_EXTENSIONS`, and files
    exceeding *max_file_size_kb*.  It stops collecting once *max_files*
    entries have been gathered.

    Args:
        repo_path: Root directory of the repository to scan.
        max_files: Maximum number of files to include in the tree.
        max_file_size_kb: Skip individual files larger than this (in KB).

    Returns:
        A list of dicts, each with keys:

        - ``path`` — path relative to *repo_path*
        - ``absolute_path`` — fully resolved path
        - ``language`` — detected language or ``None``
        - ``size_bytes`` — file size in bytes
        - ``is_analyzable`` — ``True`` when the file has a known language
    """
    root = Path(repo_path).resolve()
    if not root.is_dir():
        logger.error("Repository path does not exist or is not a directory: %s", root)
        return []

    file_tree: list[dict] = []
    skipped_dirs = 0
    skipped_binary = 0
    skipped_size = 0

    for item in sorted(root.rglob("*")):
        if len(file_tree) >= max_files:
            logger.warning(
                "Reached max_files limit (%d). Remaining files skipped.", max_files
            )
            break

        # Skip ignored directories / paths
        try:
            relative = item.relative_to(root)
        except ValueError:
            continue

        if should_ignore(relative):
            if item.is_dir():
                skipped_dirs += 1
            continue

        if not item.is_file():
            continue

        # Skip binary extensions
        if item.suffix.lower() in BINARY_EXTENSIONS:
            skipped_binary += 1
            continue

        # Skip oversized files
        try:
            size_bytes = item.stat().st_size
        except OSError:
            continue

        if size_bytes > max_file_size_kb * 1024:
            skipped_size += 1
            logger.debug("Skipping oversized file (%d KB): %s", size_bytes // 1024, relative)
            continue

        language = detect_language(item)
        file_tree.append(
            {
                "path": str(relative),
                "absolute_path": str(item),
                "language": language,
                "size_bytes": size_bytes,
                "is_analyzable": language is not None,
            }
        )

    logger.info(
        "File tree built — %d files collected, %d dirs ignored, "
        "%d binary skipped, %d oversized skipped",
        len(file_tree),
        skipped_dirs,
        skipped_binary,
        skipped_size,
    )
    return file_tree


# ---------------------------------------------------------------------------
# Language stats
# ---------------------------------------------------------------------------


def detect_languages(file_tree: list[dict]) -> dict[str, int]:
    """Count the number of files per detected language.

    Args:
        file_tree: The output of :func:`build_file_tree`.

    Returns:
        A ``{language: count}`` mapping sorted by count (descending).
    """
    counts: dict[str, int] = {}
    for entry in file_tree:
        lang = entry.get("language")
        if lang:
            counts[lang] = counts.get(lang, 0) + 1

    sorted_counts = dict(sorted(counts.items(), key=lambda kv: kv[1], reverse=True))
    logger.debug("Language distribution: %s", sorted_counts)
    return sorted_counts


# ---------------------------------------------------------------------------
# Safe file reader
# ---------------------------------------------------------------------------


def read_file_safe(file_path: str, max_size_kb: int = 300) -> Optional[str]:
    """Read a text file with graceful encoding fallback.

    Tries UTF-8 first, then falls back to ``latin-1`` (which never
    raises a decode error). Returns ``None`` for files exceeding
    *max_size_kb* or on I/O failure.

    Args:
        file_path: Absolute or relative path to the file.
        max_size_kb: Maximum file size in kilobytes.

    Returns:
        The file contents as a string, or ``None`` on failure.
    """
    path = Path(file_path)

    try:
        size = path.stat().st_size
        if size > max_size_kb * 1024:
            logger.debug("File too large to read (%d KB): %s", size // 1024, path)
            return None
    except OSError as exc:
        logger.warning("Cannot stat file %s: %s", path, exc)
        return None

    for encoding in ("utf-8", "latin-1"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
        except OSError as exc:
            logger.warning("Cannot read file %s: %s", path, exc)
            return None

    logger.warning("All encoding attempts failed for: %s", path)
    return None
