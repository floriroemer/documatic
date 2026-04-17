"""
Documatic — Intelligent Python documentation generator with interactive web UI.

Documatic parses Python source code, extracts structured documentation,
and generates beautiful, interactive HTML documentation sites.

Public API
----------
build : callable
    Main entry point — parse a package and generate documentation.
serve : callable
    Start the live-preview documentation server.
init : callable
    Initialize a documatic configuration file in the current project.
"""

from __future__ import annotations

__version__ = "0.1.0"
__all__ = [
    "build",
    "serve",
    "init",
    "get_version",
]


def build(
    source_path: str = ".",
    output_path: str = "./docs",
    *,
    config: str | None = None,
    theme: str = "default",
    include_private: bool = False,
    include_dunder: bool = False,
    watch: bool = False,
) -> str:
    """Parse a Python package and generate documentation.

    This is the main entry point for Documatic.  It orchestrates the
    full build pipeline:

    1. Load configuration (from ``documatic.toml``, ``pyproject.toml``,
       or defaults).
    2. Parse the source code into a
       :class:`~documatic.parser.models.DocumentationIndex`.
    3. Generate the React static site.
    4. Generate the FastAPI server and data files.
    5. Bundle everything into a clean output directory.

    Parameters
    ----------
    source_path : str
        Path to the Python package or module to document.
    output_path : str
        Directory where generated documentation will be written.
    config : str | None
        Path to a ``documatic.toml`` config file.  If *None*, defaults
        are used, with optional fallback to ``pyproject.toml``.
    theme : str
        Name of the HTML theme to use for the generated site.
    include_private : bool
        Whether to include ``_private`` members in the output.
    include_dunder : bool
        Whether to include ``__dunder__`` members in the output.
    watch : bool
        If *True*, re-generate documentation on every file change.

    Returns
    -------
    str
        The absolute path to the generated documentation directory.

    Raises
    ------
    FileNotFoundError
        If the source path does not exist.
    BundlerError
        If any build step fails.
    ValidationError
        If required output files are missing after bundling.
    """
    from documatic.utils.config import DocumaticConfig, load_config
    from documatic.bundler.bundler import Bundler, BuildError

    # ── Load configuration ──────────────────────────────────────────
    if config:
        # Explicit config file provided
        cfg = load_config(config)
    else:
        # Try to auto-discover config files
        cfg = _auto_load_config(source_path, output_path, theme, include_private, include_dunder)

    # ── Override config with explicit parameters if provided ─────────
    if source_path != ".":
        cfg.source_path = source_path
    if output_path != "./docs":
        cfg.output_path = output_path
    if theme != "default":
        cfg.theme = theme
    if include_private:
        cfg.include_private = True
    if include_dunder:
        cfg.include_dunder = True

    # ── Run the build pipeline ──────────────────────────────────────
    try:
        bundler = Bundler(cfg)
        output_dir = bundler.build()
    except BuildError as exc:
        print(f"\n✘ Build failed: {exc}")
        raise
    except Exception as exc:
        print(f"\n✘ Unexpected error: {exc}")
        raise

    # ── Watch mode ──────────────────────────────────────────────────
    if watch:
        _watch_and_rebuild(source_path, output_path, cfg)

    return output_dir


def serve(
    source_path: str = ".",
    port: int = 8321,
    *,
    config: str | None = None,
    host: str = "127.0.0.1",
    reload: bool = True,
) -> None:
    """Start the live-preview documentation server.

    Parameters
    ----------
    source_path : str
        Path to the Python package to document.
    port : int
        Port number for the web server.
    config : str | None
        Path to a ``documatic.toml`` config file.
    host : str
        Bind address for the server.
    reload : bool
        Auto-reload the server when source files change.
    """
    import uvicorn
    from documatic.api.app import create_app
    from documatic.utils.config import DocumaticConfig, load_config

    cfg = load_config(config) if config else DocumaticConfig(source_path=source_path)
    app = create_app(cfg)
    uvicorn.run(app, host=host, port=port, reload=reload)


def init(path: str = ".", *, force: bool = False) -> str:
    """Initialize a ``documatic.toml`` config file in the current project.

    Parameters
    ----------
    path : str
        Directory where the config file should be created.
    force : bool
        Overwrite an existing config file if *True*.

    Returns
    -------
    str
        Path to the created configuration file.
    """
    from documatic.utils.config import create_default_config
    return create_default_config(path, force=force)


def get_version() -> str:
    """Return the current Documatic version string."""
    return __version__


# ── Private helpers ──────────────────────────────────────────────────────────


def _auto_load_config(
    source_path: str,
    output_path: str,
    theme: str,
    include_private: bool,
    include_dunder: bool,
) -> DocumaticConfig:
    """Try to auto-discover and load configuration.

    Looks for ``documatic.toml`` and ``pyproject.toml`` in the source
    directory and parent directories.  Falls back to default config if
    neither is found.

    Parameters
    ----------
    source_path : str
        Path to the source directory.
    output_path : str
        Default output path.
    theme : str
        Default theme name.
    include_private : bool
        Whether to include private members.
    include_dunder : bool
        Whether to include dunder members.

    Returns
    -------
    DocumaticConfig
        The loaded or default configuration.
    """
    from documatic.utils.config import DocumaticConfig, load_config
    from pathlib import Path

    source = Path(source_path).resolve()

    # Search for documatic.toml
    search_paths = [source, source.parent]
    for search_dir in search_paths:
        documatic_toml = search_dir / "documatic.toml"
        if documatic_toml.exists():
            try:
                cfg = load_config(str(documatic_toml))
                print(f"  Loaded config from {documatic_toml}")
                return cfg
            except Exception:
                pass

        # Check pyproject.toml for [tool.documatic] section
        pyproject_toml = search_dir / "pyproject.toml"
        if pyproject_toml.exists():
            try:
                cfg = _load_from_pyproject(pyproject_toml)
                if cfg is not None:
                    print(f"  Loaded config from {pyproject_toml}")
                    return cfg
            except Exception:
                pass

    # Fall back to default config
    return DocumaticConfig(
        source_path=source_path,
        output_path=output_path,
        theme=theme,
        include_private=include_private,
        include_dunder=include_dunder,
    )


def _load_from_pyproject(pyproject_path) -> "DocumaticConfig | None":
    """Try to load DocumaticConfig from a ``pyproject.toml`` file.

    Looks for a ``[tool.documatic]`` section.

    Parameters
    ----------
    pyproject_path : Path
        Path to the ``pyproject.toml`` file.

    Returns
    -------
    DocumaticConfig | None
        The loaded config, or None if no documatic section is found.
    """
    from documatic.utils.config import DocumaticConfig

    try:
        import tomllib
    except ModuleNotFoundError:
        import tomli as tomllib  # type: ignore[no-redef]

    try:
        with open(pyproject_path, "rb") as fh:
            data = tomllib.load(fh)
    except Exception:
        return None

    tool_section = data.get("tool", {}).get("documatic")
    if not tool_section:
        return None

    project_section = tool_section.pop("project", {})
    ignore_section = tool_section.pop("ignore", {})

    return DocumaticConfig(
        source_path=tool_section.get("source_path", "."),
        output_path=tool_section.get("output_path", "./docs"),
        theme=tool_section.get("theme", "default"),
        include_private=tool_section.get("include_private", False),
        include_dunder=tool_section.get("include_dunder", False),
        project_name=project_section.get("name", ""),
        project_version=project_section.get("version", ""),
        project_description=project_section.get("description", ""),
        project_author=project_section.get("author", ""),
        project_url=project_section.get("url", ""),
        ignore_patterns=ignore_section.get("patterns", []),
        _config_file_path=str(pyproject_path),
    )


def _watch_and_rebuild(source_path: str, output_path: str, cfg) -> None:
    """Watch for file changes and rebuild documentation.

    Parameters
    ----------
    source_path : str
        Path to the source directory.
    output_path : str
        Path to the output directory.
    cfg : DocumaticConfig
        The configuration object.
    """
    import time
    from pathlib import Path

    try:
        from watchdog.observers import Observer
        from watchdog.events import FileSystemEventHandler
    except ImportError:
        print("  ⚠ watchdog not installed. Install with: pip install watchdog")
        print("  ⚠ Watch mode disabled.")
        return

    from documatic.bundler.bundler import Bundler

    class RebuildHandler(FileSystemEventHandler):
        """Rebuild documentation when Python files change."""

        def __init__(self, cfg):
            self.cfg = cfg
            self._last_rebuild = 0
            self._debounce_seconds = 1.0

        def on_modified(self, event):
            if not event.src_path.endswith(".py"):
                return

            now = time.time()
            if now - self._last_rebuild < self._debounce_seconds:
                return

            self._last_rebuild = now
            print(f"\n  File changed: {event.src_path}")
            print("  Rebuilding …")

            try:
                bundler = Bundler(self.cfg)
                bundler.build()
            except Exception as exc:
                print(f"  ✘ Rebuild failed: {exc}")

    source = Path(source_path).resolve()
    handler = RebuildHandler(cfg)
    observer = Observer()
    observer.schedule(handler, str(source), recursive=True)
    observer.start()

    print(f"\n  👀 Watching {source} for changes … (Ctrl+C to stop)")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
        print("\n  Stopped watching.")
    observer.join()