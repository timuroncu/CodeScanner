"""Agentic SAST Pipeline - AI-Powered Security Analysis
Entry point for the CLI application.
"""
import sys
import asyncio
from dotenv import load_dotenv
import typer
from rich.console import Console
from rich.panel import Panel

# Load environment before anything else
load_dotenv()

import os
import site

# Ensure user site package binaries are in PATH (especially on Windows)
user_scripts = (
    os.path.join(site.USER_BASE, f"Python{sys.version_info.major}{sys.version_info.minor}", "Scripts")
    if os.name == "nt"
    else os.path.join(site.USER_BASE, "bin")
)
if os.path.exists(user_scripts) and user_scripts not in os.environ.get("PATH", ""):
    os.environ["PATH"] = user_scripts + os.pathsep + os.environ.get("PATH", "")

from config.settings import get_settings
from pipeline.orchestrator import PipelineOrchestrator
from utils.logging import setup_logging, get_logger

app = typer.Typer(
    name='agentic-sast',
    help='AI-Powered Static Application Security Testing Pipeline',
    no_args_is_help=True,
)
console = Console()


@app.command()
def scan(repo_url: str = typer.Argument(..., help='GitHub repository URL to scan')):
    """Scan a GitHub repository for security vulnerabilities."""
    # Initialize settings and logging
    try:
        settings = get_settings()
    except Exception as e:
        console.print(f'[bold red]Configuration Error:[/] {e}')
        console.print('[dim]Ensure .env file exists with required configuration.[/]')
        raise typer.Exit(code=2)

    setup_logging(settings.LOG_LEVEL)
    logger = get_logger('main')

    # Validate settings
    settings.validate_api_keys()

    # Run pipeline
    try:
        orchestrator = PipelineOrchestrator()
        report = asyncio.run(orchestrator.run(repo_url))

        # Exit code based on findings
        if report.summary.true_positives > 0:
            raise typer.Exit(code=1)
        raise typer.Exit(code=0)

    except KeyboardInterrupt:
        console.print('\n[yellow]Scan interrupted by user.[/]')
        raise typer.Exit(code=2)
    except typer.Exit:
        raise
    except Exception as e:
        logger.error(f'Pipeline failed: {e}', exc_info=True)
        console.print(f'[bold red]Pipeline Error:[/] {e}')
        raise typer.Exit(code=2)


if __name__ == '__main__':
    app()
