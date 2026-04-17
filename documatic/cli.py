"""Click-based command-line interface for Documatic.

Provides the ``documatic`` CLI with the following commands:

- ``documatic build`` — Parse a package and generate documentation.
- ``documatic serve`` — Start the live-preview documentation server.
- ``documatic init``  — Create a default configuration file.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import click
from rich.console import Console

console = Console()

# ── Helpers ──────────────────────────────────────────────────────────────────


def _echo_success(message: str) -> None:
    console.print(f"[bold green]✔[/] {message}")


def _echo_error(message: str) -> None:
    console.print(f"[bold red]✘[/] {message}")


def _echo_info(message: str) -> None:
    console.print(f"[bold blue]ℹ[/] {message}")


# ── Root group ───────────────────────────────────────────────────────────────


@click.group()
@click.version_option(package_name="documatic", prog_name="documatic")
def cli() -> None:
    """Documatic — Intelligent Python documentation generator."""
    pass


# ── build ────────────────────────────────────────────────────────────────────


@cli.command()
@click.argument(
    "source_path",
    type=click.Path(exists=True, file_okay=False, dir_okay=True, readable=True),
    default=".",
)
@click.option(
    "-o", "--output",
    type=click.Path(file_okay=False, dir_okay=True),
    default="./docs",
    help="Output directory for generated documentation.",
)
@click.option(
    "-c", "--config",
    type=click.Path(exists=True, dir_okay=False),
    default=None,
    help="Path to a documatic.toml configuration file.",
)
@click.option(
    "--theme",
    type=str,
    default="default",
    help="HTML theme name.",
)
@click.option(
    "--include-private/--no-include-private",
    default=False,
    help="Include _private members.",
)
@click.option(
    "--include-dunder/--no-include-dunder",
    default=False,
    help="Include __dunder__ members.",
)
@click.option(
    "-w", "--watch",
    is_flag=True,
    default=False,
    help="Watch for file changes and rebuild automatically.",
)
def build(
    source_path: str,
    output: str,
    config: Optional[str],
    theme: str,
    include_private: bool,
    include_dunder: bool,
    watch: bool,
) -> None:
    """Parse a Python package and generate documentation.

    SOURCE_PATH is the path to the Python package directory (default: current directory).
    """
    from documatic import build as _build

    _echo_info(f"Parsing package at [cyan]{source_path}[/] …")

    try:
        result = _build(
            source_path=source_path,
            output_path=output,
            config=config,
            theme=theme,
            include_private=include_private,
            include_dunder=include_dunder,
            watch=watch,
        )
        _echo_success(f"Documentation generated at [cyan]{result}[/]")
    except Exception as exc:
        _echo_error(str(exc))
        raise SystemExit(1) from exc


# ── serve ────────────────────────────────────────────────────────────────────


@cli.command()
@click.argument(
    "source_path",
    type=click.Path(exists=True, file_okay=False, dir_okay=True, readable=True),
    default=".",
)
@click.option(
    "-p", "--port",
    type=int,
    default=8321,
    help="Port for the documentation server.",
)
@click.option(
    "--host",
    type=str,
    default="127.0.0.1",
    help="Host bind address.",
)
@click.option(
    "-c", "--config",
    type=click.Path(exists=True, dir_okay=False),
    default=None,
    help="Path to a documatic.toml configuration file.",
)
@click.option(
    "--reload/--no-reload",
    default=True,
    help="Auto-reload on source changes.",
)
def serve(
    source_path: str,
    port: int,
    host: str,
    config: Optional[str],
    reload: bool,
) -> None:
    """Start the live-preview documentation server.

    SOURCE_PATH is the path to the Python package directory (default: current directory).
    """
    from documatic import serve as _serve

    _echo_info(f"Starting server at [cyan]http://{host}:{port}[/] …")
    _serve(
        source_path=source_path,
        port=port,
        host=host,
        config=config,
        reload=reload,
    )


# ── init ─────────────────────────────────────────────────────────────────────


@cli.command()
@click.argument(
    "path",
    type=click.Path(exists=True, file_okay=False, dir_okay=True, writable=True),
    default=".",
)
@click.option(
    "--force",
    is_flag=True,
    default=False,
    help="Overwrite existing config file.",
)
def init(path: str, force: bool) -> None:
    """Create a default documatic.toml configuration file.

    PATH is the directory where the config file will be created (default: current directory).
    """
    from documatic import init as _init

    try:
        config_path = _init(path, force=force)
        _echo_success(f"Configuration file created at [cyan]{config_path}[/]")
    except FileExistsError:
        _echo_error("Configuration file already exists. Use --force to overwrite.")
        raise SystemExit(1)
    except Exception as exc:
        _echo_error(str(exc))
        raise SystemExit(1) from exc