"""Configuration management for Documatic.

Provides the :class:`DocumaticConfig` dataclass and helpers for loading
configuration from ``documatic.toml`` files.
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:
    import tomli as tomllib  # type: ignore[no-redef]  # fallback for 3.10


# ── Default configuration ───────────────────────────────────────────────────

_DEFAULT_CONFIG_FILENAME = "documatic.toml"

_DEFAULT_CONFIG_CONTENT = """\
# Documatic configuration file
# See https://github.com/nira/documatic for full reference

[documatic]
# Path to the Python package to document (relative to this file)
source_path = "."

# Directory where generated documentation will be written
output_path = "./docs"

# HTML theme name
theme = "default"

# Whether to include _private members
include_private = false

# Whether to include __dunder__ members
include_dunder = false

# Project metadata
[documatic.project]
name = ""
version = ""
description = ""
author = ""
url = ""

# Ignore patterns (glob-style)
[documatic.ignore]
patterns = []
"""


# ── DocumaticConfig dataclass ────────────────────────────────────────────────


@dataclass
class DocumaticConfig:
    """Central configuration for a Documatic run.

    Attributes
    ----------
    source_path : str
        Path to the Python package or module to document.
    output_path : str
        Directory where generated documentation will be written.
    theme : str
        Name of the HTML theme to use.
    include_private : bool
        Whether to include ``_private`` members.
    include_dunder : bool
        Whether to include ``__dunder__`` members.
    project_name : str
        Human-readable project name (used in page titles etc.).
    project_version : str
        Project version string.
    project_description : str
        Short project description.
    project_author : str
        Author name(s).
    project_url : str
        Project homepage / repository URL.
    ignore_patterns : list[str]
        Glob-style patterns for files/directories to skip.
    """

    # ── Core paths ──
    source_path: str = "."
    output_path: str = "./docs"

    # ── Theme ──
    theme: str = "default"

    # ── Filtering ──
    include_private: bool = False
    include_dunder: bool = False

    # ── Project metadata ──
    project_name: str = ""
    project_version: str = ""
    project_description: str = ""
    project_author: str = ""
    project_url: str = ""

    # ── Ignore patterns ──
    ignore_patterns: list[str] = field(default_factory=list)

    # ── Internal ──
    _config_file_path: str | None = field(default=None, repr=False)

    # ── Derived helpers ──

    @property
    def source(self) -> Path:
        """Resolved absolute path to the source directory."""
        base = Path(self._config_file_path).parent if self._config_file_path else Path.cwd()
        return (base / self.source_path).resolve()

    @property
    def output(self) -> Path:
        """Resolved absolute path to the output directory."""
        base = Path(self._config_file_path).parent if self._config_file_path else Path.cwd()
        return (base / self.output_path).resolve()

    def should_ignore(self, path: Path) -> bool:
        """Check whether *path* matches any ignore pattern.

        Uses :class:`pathlib.PurePath.match` for glob-style matching.
        """
        import pathspec

        if not self.ignore_patterns:
            return False

        spec = pathspec.PathSpec.from_lines("gitwildmatch", self.ignore_patterns)
        return spec.match_file(str(path))


# ── Config loading ───────────────────────────────────────────────────────────


def load_config(config_path: str | Path) -> DocumaticConfig:
    """Load a :class:`DocumaticConfig` from a TOML file.

    Parameters
    ----------
    config_path : str | Path
        Path to the ``documatic.toml`` file.

    Returns
    -------
    DocumaticConfig
        Populated configuration object.

    Raises
    ------
    FileNotFoundError
        If the config file does not exist.
    """
    config_path = Path(config_path).resolve()

    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with open(config_path, "rb") as fh:
        data: dict[str, Any] = tomllib.load(fh)

    doc_section = data.get("documatic", {})

    project_section = doc_section.pop("project", {})
    ignore_section = doc_section.pop("ignore", {})

    cfg = DocumaticConfig(
        source_path=doc_section.get("source_path", "."),
        output_path=doc_section.get("output_path", "./docs"),
        theme=doc_section.get("theme", "default"),
        include_private=doc_section.get("include_private", False),
        include_dunder=doc_section.get("include_dunder", False),
        project_name=project_section.get("name", ""),
        project_version=project_section.get("version", ""),
        project_description=project_section.get("description", ""),
        project_author=project_section.get("author", ""),
        project_url=project_section.get("url", ""),
        ignore_patterns=ignore_section.get("patterns", []),
        _config_file_path=str(config_path),
    )

    return cfg


def create_default_config(directory: str | Path = ".", *, force: bool = False) -> str:
    """Create a default ``documatic.toml`` config file.

    Parameters
    ----------
    directory : str | Path
        Directory where the config file will be written.
    force : bool
        If *True*, overwrite an existing file.

    Returns
    -------
    str
        Absolute path to the created configuration file.

    Raises
    ------
    FileExistsError
        If the file already exists and *force* is *False*.
    """
    directory = Path(directory).resolve()
    config_file = directory / _DEFAULT_CONFIG_FILENAME

    if config_file.exists() and not force:
        raise FileExistsError(
            f"Configuration file already exists: {config_file}. Use force=True to overwrite."
        )

    config_file.write_text(_DEFAULT_CONFIG_CONTENT, encoding="utf-8")
    return str(config_file)