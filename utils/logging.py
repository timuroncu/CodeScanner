"""
Structured logging setup using Rich.

Provides a centralized logging configuration with rich formatting,
colored output, and detailed tracebacks for the Agentic SAST Pipeline.

Usage:
    from utils.logging import setup_logging, get_logger, console

    setup_logging(level='DEBUG')
    logger = get_logger(__name__)
    logger.info("Pipeline started")
    console.print("[bold green]Done![/bold green]")
"""

import logging

from rich.console import Console
from rich.logging import RichHandler


# Module-level Rich console instance for direct rich output
# (panels, tables, progress bars, etc.)
console = Console()


def setup_logging(level: str = "INFO") -> logging.Logger:
    """Configure the root logger with a RichHandler for structured output.

    Sets up the root logger with rich tracebacks, colored level indicators,
    and a clean ``[logger_name] message`` format. Calling this function
    multiple times is safe — it clears existing handlers before attaching
    a new one.

    Args:
        level: Logging level string (e.g. ``'DEBUG'``, ``'INFO'``,
               ``'WARNING'``, ``'ERROR'``, ``'CRITICAL'``).
               Defaults to ``'INFO'``.

    Returns:
        The configured root :class:`logging.Logger`.

    Example::

        logger = setup_logging("DEBUG")
        logger.info("Root logger is ready")
    """
    numeric_level = getattr(logging, level.upper(), logging.INFO)

    rich_handler = RichHandler(
        rich_tracebacks=True,
        tracebacks_show_locals=True,
        show_time=True,
        show_path=False,
        markup=True,
    )
    rich_handler.setFormatter(logging.Formatter("[%(name)s] %(message)s"))

    root_logger = logging.getLogger()
    # Remove any previously-attached handlers to avoid duplicate output
    root_logger.handlers.clear()
    root_logger.setLevel(numeric_level)
    root_logger.addHandler(rich_handler)

    return root_logger


def get_logger(name: str) -> logging.Logger:
    """Return a named logger that inherits the root configuration.

    This is a thin convenience wrapper around :func:`logging.getLogger`
    to keep imports consistent across the codebase.

    Args:
        name: Logger name — typically ``__name__`` of the calling module.

    Returns:
        A :class:`logging.Logger` bound to *name*.

    Example::

        logger = get_logger(__name__)
        logger.debug("Module-level logger created")
    """
    return logging.getLogger(name)
