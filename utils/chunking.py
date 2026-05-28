"""
Token-safe code chunking utilities.

Splits source files into LLM-friendly chunks that respect line and
logical boundaries (function / class definitions).  Also provides
helpers for extracting import statements, function signatures, and
building contextual code windows around specific vulnerability lines.

Chunking strategy
-----------------
1. Estimate token count via a simple ``len(text) / 4`` heuristic.
2. Split the content into lines.
3. Walk through lines accumulating a chunk. When the chunk approaches
   *max_tokens*, look backwards for a natural break point (blank line,
   ``def``, ``class``, closing brace) to make the split cleaner.
4. Each chunk is a self-contained string that can be sent to an LLM.

Usage:
    from utils.chunking import chunk_code, build_code_context

    chunks = chunk_code(source_code, max_tokens=3000)
    context = build_code_context("src/app.py", source_code, vuln_line=42)
"""

from __future__ import annotations

import re
from typing import Optional

from utils.logging import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Token estimation
# ---------------------------------------------------------------------------


def estimate_tokens(text: str) -> int:
    """Rough token-count estimation for an English / code string.

    Uses the widely-accepted heuristic of **1 token ≈ 4 characters**.
    This is intentionally conservative so that downstream callers stay
    within model context limits.

    Args:
        text: The input text to estimate.

    Returns:
        Approximate number of tokens.
    """
    return max(1, len(text) // 4)


# ---------------------------------------------------------------------------
# Boundary helpers (private)
# ---------------------------------------------------------------------------

_BOUNDARY_RE = re.compile(
    r"^\s*(?:def |class |function |func |fn |pub fn |async def |export |"
    r"public |private |protected |package |\}|^\s*$)",
    re.MULTILINE,
)


def _is_boundary_line(line: str) -> bool:
    """Return ``True`` if *line* looks like a natural split point."""
    stripped = line.strip()
    if not stripped:
        return True  # blank line
    return bool(_BOUNDARY_RE.match(line))


# ---------------------------------------------------------------------------
# Code chunking
# ---------------------------------------------------------------------------


def chunk_code(content: str, max_tokens: int = 3000) -> list[str]:
    """Split *content* into token-safe chunks respecting line boundaries.

    The algorithm accumulates lines until *max_tokens* is approached,
    then scans backwards (up to 15 lines) for a natural code boundary
    to make the split cleaner.  If no boundary is found the chunk is
    split at the hard token limit.

    Args:
        content: The full source-code string.
        max_tokens: Target maximum tokens per chunk. Actual chunks may
            be slightly larger when no clean boundary is found.

    Returns:
        A list of code-chunk strings. An empty list is returned when
        *content* is empty.
    """
    if not content or not content.strip():
        return []

    total_tokens = estimate_tokens(content)
    if total_tokens <= max_tokens:
        return [content]

    lines = content.split("\n")
    chunks: list[str] = []
    current_lines: list[str] = []
    current_tokens = 0

    for line in lines:
        line_tokens = estimate_tokens(line)
        current_tokens += line_tokens
        current_lines.append(line)

        if current_tokens >= max_tokens:
            # Try to find a cleaner split point by scanning backwards
            split_idx = len(current_lines) - 1
            lookback = min(15, len(current_lines) - 1)

            for i in range(split_idx, split_idx - lookback, -1):
                if i <= 0:
                    break
                if _is_boundary_line(current_lines[i]):
                    split_idx = i
                    break

            chunk_lines = current_lines[: split_idx + 1]
            remainder = current_lines[split_idx + 1 :]

            chunk_text = "\n".join(chunk_lines)
            if chunk_text.strip():
                chunks.append(chunk_text)

            current_lines = remainder
            current_tokens = estimate_tokens("\n".join(current_lines))

    # Flush remaining lines
    if current_lines:
        remainder_text = "\n".join(current_lines)
        if remainder_text.strip():
            chunks.append(remainder_text)

    logger.debug(
        "Chunked %d tokens into %d chunk(s) (max_tokens=%d)",
        total_tokens,
        len(chunks),
        max_tokens,
    )
    return chunks


# ---------------------------------------------------------------------------
# Import extraction
# ---------------------------------------------------------------------------

_IMPORT_RE = re.compile(
    r"^\s*(?:import\s+.+|from\s+\S+\s+import\s+.+|"
    r"require\s*\(.+\)|"
    r"#include\s+[<\"].+[>\"]|"
    r"using\s+\S+;|"
    r"use\s+\S+)",
    re.MULTILINE,
)


def extract_imports(content: str) -> list[str]:
    """Extract import / include statements from source code.

    Supports Python (``import`` / ``from … import``), JavaScript
    (``require``), C/C++ (``#include``), C# (``using``), and Rust/Go
    (``use``).

    Args:
        content: Source-code string.

    Returns:
        A list of import statement strings (stripped of leading
        whitespace).
    """
    matches = _IMPORT_RE.findall(content)
    imports = [m.strip() for m in matches]
    logger.debug("Extracted %d import statement(s)", len(imports))
    return imports


# ---------------------------------------------------------------------------
# Function extraction
# ---------------------------------------------------------------------------

_FUNC_RE = re.compile(
    r"^\s*(?:(?:async\s+)?def\s+(\w+)|"           # Python
    r"(?:export\s+)?(?:async\s+)?function\s+(\w+)|"  # JavaScript
    r"(?:pub\s+)?fn\s+(\w+)|"                       # Rust
    r"func\s+(\w+)|"                                # Go
    r"(?:public|private|protected|static|\s)+[\w<>\[\]]+\s+(\w+)\s*\()",  # Java / C# / C++
    re.MULTILINE,
)


def extract_functions(content: str) -> list[dict]:
    """Extract function/method signatures with approximate line ranges.

    Uses a best-effort regex approach. For each detected function the
    ``end_line`` is estimated by scanning forward for the next function
    definition or the end of the file.

    Args:
        content: Source-code string.

    Returns:
        A list of dicts with keys:

        - ``name`` — function name
        - ``start_line`` — 1-indexed line number of the definition
        - ``end_line`` — estimated 1-indexed end line
        - ``signature`` — the matched definition line (trimmed)
    """
    lines = content.split("\n")
    functions: list[dict] = []
    func_starts: list[tuple[str, int]] = []

    for i, line in enumerate(lines, start=1):
        match = _FUNC_RE.match(line)
        if match:
            # Grab the first non-None capturing group as the name
            name = next((g for g in match.groups() if g is not None), "unknown")
            func_starts.append((name, i))

    for idx, (name, start) in enumerate(func_starts):
        # End line = start of next function − 1, or EOF
        if idx + 1 < len(func_starts):
            end = func_starts[idx + 1][1] - 1
        else:
            end = len(lines)

        functions.append(
            {
                "name": name,
                "start_line": start,
                "end_line": end,
                "signature": lines[start - 1].strip(),
            }
        )

    logger.debug("Extracted %d function signature(s)", len(functions))
    return functions


# ---------------------------------------------------------------------------
# Vulnerability context builder
# ---------------------------------------------------------------------------


def build_code_context(
    file_path: str,
    content: str,
    vulnerability_line: int,
    context_lines: int = 20,
) -> str:
    """Build a focused code window surrounding a reported vulnerability.

    Produces a string containing a header with the file path and line
    range, followed by the relevant source lines with line numbers.

    Args:
        file_path: Path to the source file (used in the header).
        content: Full source-code string of the file.
        vulnerability_line: 1-indexed line number of the vulnerability.
        context_lines: Number of lines to include above and below the
            target line.

    Returns:
        A formatted code-context string ready to be included in an LLM
        prompt.
    """
    lines = content.split("\n")
    total = len(lines)

    start = max(0, vulnerability_line - 1 - context_lines)
    end = min(total, vulnerability_line + context_lines)

    context_block = [
        f"--- {file_path} (lines {start + 1}-{end}) ---",
    ]

    for i in range(start, end):
        marker = " >>> " if i == vulnerability_line - 1 else "     "
        context_block.append(f"{marker}{i + 1:>5} | {lines[i]}")

    context_block.append("--- end ---")

    return "\n".join(context_block)
