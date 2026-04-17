"""
Documatic Bundler — assembles the final documentation output directory.

The :class:`Bundler` class orchestrates the full documentation build
pipeline:

1. **Parse** — Walk the Python source tree and produce a
   :class:`~documatic.parser.models.DocumentationIndex`.
2. **Generate React site** — Build the static React documentation UI.
3. **Generate API server** — Create the FastAPI application and data
   files.
4. **Bundle** — Combine everything into a clean, deployable output
   directory.

The final output structure is::

    output_path/
    ├── docs_server.py          # FastAPI application
    ├── static/                 # Built React site (HTML/CSS/JS)
    │   ├── index.html
    │   ├── assets/
    │   │   ├── *.js
    │   │   ├── *.css
    │   │   └── ...
    │   └── favicon.svg
    ├── data/
    │   ├── documentation.json  # Full documentation data
    │   ├── search_index.json   # Flat search index for API queries
    │   ├── hierarchy.json      # Class inheritance tree
    │   └── stats.json          # Documentation statistics
    ├── search_index.json        # Search index (root-level copy)
    ├── docs_data.json           # Documentation data (root-level copy)
    ├── requirements.txt         # Python dependencies
    └── README.md               # Run instructions

Usage::

    from documatic.bundler import Bundler
    from documatic.utils.config import DocumaticConfig

    cfg = DocumaticConfig(source_path="mypackage", output_path="./docs")
    bundler = Bundler(cfg)
    output_dir = bundler.build()
    print(f"Documentation generated at: {output_dir}")
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from documatic.parser.models import DocumentationIndex
from documatic.utils.config import DocumaticConfig


# ---------------------------------------------------------------------------
# Custom exceptions
# ---------------------------------------------------------------------------

class BundlerError(Exception):
    """Raised when the bundler encounters a recoverable error."""


class BuildError(BundlerError):
    """Raised when a build step (parse, generate, etc.) fails."""


class ValidationError(BundlerError):
    """Raised when required output files are missing or invalid."""


# ---------------------------------------------------------------------------
# Bundler class
# ---------------------------------------------------------------------------

class Bundler:
    """Orchestrate the full Documatic build pipeline.

    The Bundler ties together the parser, React generator, and API
    generator, then assembles all outputs into a single deployable
    directory.

    Parameters
    ----------
    config : DocumaticConfig
        Configuration controlling the build (source path, output path,
        theme, filtering, etc.).
    """

    def __init__(self, config: DocumaticConfig) -> None:
        self.config = config
        self._index: Optional[DocumentationIndex] = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def build(self) -> str:
        """Run the full build pipeline and return the output directory path.

        This method executes the following steps in order:

        1. Parse the source code into a :class:`DocumentationIndex`.
        2. Generate the React static site.
        3. Generate the FastAPI server and data files.
        4. Bundle everything into the final output directory.

        Returns
        -------
        str
            The absolute path to the generated documentation directory.

        Raises
        ------
        BuildError
            If any build step fails.
        ValidationError
            If required output files are missing after bundling.
        """
        print(f"\n{'='*60}")
        print(f"  Documatic — Building documentation")
        print(f"{'='*60}\n")

        # Step 1: Parse
        print("[1/4] Parsing source code …")
        self._index = self._parse()
        print(f"       Found {len(self._index.modules)} module(s), "
              f"{len(self._index.classes)} class(es), "
              f"{len(self._index.functions)} function(s)")

        # Step 2: Generate React site
        print("[2/4] Generating React documentation site …")
        self._generate_react()
        print("       React site generated")

        # Step 3: Generate API server
        print("[3/4] Generating FastAPI server and data files …")
        self._generate_api()
        print("       API server generated")

        # Step 4: Finalise and validate
        print("[4/4] Finalising output …")
        self._finalise()
        print("       Output finalised")

        # Validate
        output_dir = str(self.config.output.resolve())
        print("\nValidating output …")
        self._validate(output_dir)

        print(f"\n{'='*60}")
        print(f"  ✔ Documentation built successfully!")
        print(f"  Output: {output_dir}")
        print(f"{'='*60}\n")

        return output_dir

    # ------------------------------------------------------------------
    # Step 1: Parse
    # ------------------------------------------------------------------

    def _parse(self) -> DocumentationIndex:
        """Parse the source code and return a DocumentationIndex.

        Uses :func:`documatic.parser.engine.parse_package` for the
        actual parsing work.

        Raises
        ------
        BuildError
            If the source path does not exist or parsing fails.
        """
        from documatic.parser.engine import parse_package

        source = self.config.source
        if not source.exists():
            raise BuildError(f"Source path does not exist: {source}")

        try:
            index = parse_package(str(source), config=self.config)
        except Exception as exc:
            raise BuildError(f"Failed to parse source code: {exc}") from exc

        return index

    # ------------------------------------------------------------------
    # Step 2: Generate React site
    # ------------------------------------------------------------------

    def _generate_react(self) -> None:
        """Generate the React static site.

        Uses :class:`~documatic.generator.react_generator.ReactGenerator`
        to render the React templates and build the static site.

        Raises
        ------
        BuildError
            If React site generation fails.
        """
        if self._index is None:
            raise BuildError("Cannot generate React site: no parsed index")

        try:
            from documatic.generator.react_generator import ReactGenerator
            generator = ReactGenerator(self._index, self.config)
            generator.generate()
        except ImportError:
            # ReactGenerator not available — fall back to basic HTML
            print("       ⚠ ReactGenerator not available, using basic HTML fallback")
            self._generate_html_fallback()
        except Exception as exc:
            raise BuildError(f"Failed to generate React site: {exc}") from exc

    def _generate_html_fallback(self) -> None:
        """Generate a basic HTML fallback when the React generator is unavailable.

        Creates a minimal static site in the output directory.
        """
        from documatic.generator.html import generate_html

        try:
            generate_html(self._index, self.config)
        except Exception as exc:
            raise BuildError(f"Failed to generate HTML fallback: {exc}") from exc

    # ------------------------------------------------------------------
    # Step 3: Generate API server
    # ------------------------------------------------------------------

    def _generate_api(self) -> None:
        """Generate the FastAPI server and data files.

        Uses :class:`~documatic.generator.api_generator.APIGenerator`
        to create the server and data files.

        Raises
        ------
        BuildError
            If API generation fails.
        """
        if self._index is None:
            raise BuildError("Cannot generate API server: no parsed index")

        from documatic.generator.api_generator import APIGenerator

        try:
            # The API generator writes directly to the output directory
            generator = APIGenerator(
                index=self._index,
                output_dir=str(self.config.output),
                host="127.0.0.1",
                port=8321,
            )
            generator.generate()
        except Exception as exc:
            raise BuildError(f"Failed to generate API server: {exc}") from exc

    # ------------------------------------------------------------------
    # Step 4: Finalise
    # ------------------------------------------------------------------

    def _finalise(self) -> None:
        """Finalise the output directory.

        Adds root-level convenience files and patches the server for
        static file serving.

        - Writes ``search_index.json`` (copy from data/)
        - Writes ``docs_data.json`` (copy from data/)
        - Writes ``requirements.txt``
        - Writes ``README.md``
        - Patches ``docs_server.py`` to serve static files
        """
        output_dir = self.config.output

        # ── Copy data files to root level for convenience ────────────
        data_dir = output_dir / "data"
        if data_dir.is_dir():
            search_index_src = data_dir / "search_index.json"
            if search_index_src.exists():
                shutil.copy2(search_index_src, output_dir / "search_index.json")
                print("       Writing search_index.json")

            docs_data_src = data_dir / "documentation.json"
            if docs_data_src.exists():
                shutil.copy2(docs_data_src, output_dir / "docs_data.json")
                print("       Writing docs_data.json")

        # ── Write requirements.txt ──────────────────────────────────
        self._write_requirements(output_dir)

        # ── Write README.md ─────────────────────────────────────────
        self._write_readme(output_dir)

        # ── Patch docs_server.py to serve static files ────────────────
        self._patch_server_for_static(output_dir)

    # ------------------------------------------------------------------
    # Output file writers
    # ------------------------------------------------------------------

    def _write_requirements(self, output_dir: Path) -> None:
        """Write requirements.txt to the output directory.

        Parameters
        ----------
        output_dir : Path
            The output directory.
        """
        content = (
            "# Auto-generated by Documatic\n"
            "# Python dependencies for the documentation server\n"
            "fastapi>=0.104.0\n"
            "uvicorn[standard]>=0.24.0\n"
        )
        (output_dir / "requirements.txt").write_text(content, encoding="utf-8")
        print("       Writing requirements.txt")

    def _write_readme(self, output_dir: Path) -> None:
        """Write README.md with run instructions.

        Parameters
        ----------
        output_dir : Path
            The output directory.
        """
        project_name = self._index.project_name if self._index else "Documentation"
        version = self._index.version if self._index and self._index.version else ""

        content = f"""\
# {project_name} — Documentation

This directory contains auto-generated documentation created by
[Documatic](https://github.com/nira/documatic).

## Quick Start

Install dependencies:

```bash
pip install -r requirements.txt
```

Start the server:

```bash
uvicorn docs_server:app
```

The server will start on http://127.0.0.1:8321 by default.

For development with auto-reload:

```bash
uvicorn docs_server:app --reload
```

## Output Structure

```
├── docs_server.py          # FastAPI application
├── static/                 # Built React site (HTML/CSS/JS)
│   ├── index.html
│   ├── assets/
│   └── favicon.svg
├── data/
│   ├── documentation.json  # Full documentation data
│   ├── search_index.json   # Search index for API queries
│   ├── hierarchy.json      # Class inheritance tree
│   └── stats.json          # Documentation statistics
├── search_index.json        # Search index (root-level copy)
├── docs_data.json           # Documentation data (root-level copy)
├── requirements.txt         # Python dependencies
└── README.md                # This file
```

## API Endpoints

All API endpoints are under the ``/docs/api/`` prefix:

| Endpoint | Method | Description |
|----------|--------|-------------|
| ``/docs/api/modules`` | GET | List all documented modules |
| ``/docs/api/modules/{{name}}`` | GET | Get module details |
| ``/docs/api/classes/{{name}}`` | GET | Get class details |
| ``/docs/api/functions/{{name}}`` | GET | Get function/method details |
| ``/docs/api/search?q=...`` | GET | Full-text search across all docs |
| ``/docs/api/hierarchy`` | GET | Class inheritance tree |
| ``/docs/api/stats`` | GET | Documentation statistics |

## For AI Agents

This API is designed for AI agents to programmatically query documentation.
All responses are structured JSON with consistent schemas.

### Quick navigation:

1. Start with ``/docs/api/stats`` to understand the project scope
2. Use ``/docs/api/search?q=keyword`` to find relevant entries
3. Use ``/docs/api/modules/{{name}}``, ``/docs/api/classes/{{name}}``, or ``/docs/api/functions/{{name}}`` for details
4. Use ``/docs/api/hierarchy`` to understand class relationships
"""
        (output_dir / "README.md").write_text(content, encoding="utf-8")
        print("       Writing README.md")

    # ------------------------------------------------------------------
    # Server patching
    # ------------------------------------------------------------------

    def _patch_server_for_static(self, output_dir: Path) -> None:
        """Patch docs_server.py to serve the React static site.

        Adds static file mounting and a catch-all route so that the
        FastAPI server serves the React SPA from the ``static/``
        directory.

        Parameters
        ----------
        output_dir : Path
            The output directory containing docs_server.py.
        """
        server_path = output_dir / "docs_server.py"
        if not server_path.exists():
            return

        content = server_path.read_text(encoding="utf-8")

        # Check if static mounting is already present
        if "StaticFiles" in content and "/static" in content:
            # Already has static serving — just make sure catch-all exists
            if "serve_spa" not in content and "/{path:path}" not in content:
                # Add catch-all route only
                catchall_code = """


# ── Catch-all route for SPA (added by Documatic bundler) ────────────────────
from fastapi.responses import FileResponse as _FileResponse
from pathlib import Path as _Path

_STATIC_DIR = _Path(__file__).parent / "static"


@app.get("/{path:path}")
async def serve_spa(path: str):
    \"\"\"Catch-all route for the React SPA.

    Serves static assets if they exist, otherwise falls back to
    index.html for client-side routing.
    \"\"\"
    # Check if the path matches a static file
    file_path = _STATIC_DIR / path
    if file_path.is_file():
        return _FileResponse(str(file_path))

    # Fall back to index.html for SPA routing
    index_path = _STATIC_DIR / "index.html"
    if index_path.exists():
        return _FileResponse(str(index_path))

    return {"message": "Documatic API is running", "version": "0.1.0"}
"""
                content += catchall_code
                server_path.write_text(content, encoding="utf-8")
            return

        # Add static file serving to the server
        static_mount_code = """


# ── Static file serving (added by Documatic bundler) ────────────────────────
import os
from pathlib import Path as _Path
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse as _FileResponse

_STATIC_DIR = _Path(__file__).parent / "static"


@app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")


@app.get("/")
async def serve_index():
    \"\"\"Serve the React SPA index page.\"\"\"
    index_path = _STATIC_DIR / "index.html"
    if index_path.exists():
        return _FileResponse(str(index_path))
    return {"message": "Documatic API is running", "version": "0.1.0"}


@app.get("/{path:path}")
async def serve_spa(path: str):
    \"\"\"Catch-all route for the React SPA.

    Serves static assets if they exist, otherwise falls back to
    index.html for client-side routing.
    \"\"\"
    # Check if the path matches a static file
    file_path = _STATIC_DIR / path
    if file_path.is_file():
        return _FileResponse(str(file_path))

    # Fall back to index.html for SPA routing
    index_path = _STATIC_DIR / "index.html"
    if index_path.exists():
        return _FileResponse(str(index_path))

    return {"message": "Documatic API is running", "version": "0.1.0"}
"""

        # Append the static serving code
        content += static_mount_code
        server_path.write_text(content, encoding="utf-8")

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def _validate(self, output_dir: str) -> None:
        """Validate that all required output files exist.

        Parameters
        ----------
        output_dir : str
            The output directory to validate.

        Raises
        ------
        ValidationError
            If required files are missing.
        """
        output_path = Path(output_dir)

        required_files = [
            "docs_server.py",
            "requirements.txt",
            "README.md",
        ]

        required_dirs = [
            "data",
        ]

        missing_files = []
        missing_dirs = []
        warnings = []

        for filename in required_files:
            if not (output_path / filename).exists():
                missing_files.append(filename)

        for dirname in required_dirs:
            if not (output_path / dirname).is_dir():
                missing_dirs.append(dirname)

        # Check for at least one data file
        data_dir = output_path / "data"
        if data_dir.is_dir():
            data_files = list(data_dir.glob("*.json"))
            if not data_files:
                missing_files.append("data/*.json (at least one data file)")
        else:
            missing_files.append("data/*.json (at least one data file)")

        # Check for static directory (warning only, not error)
        static_dir = output_path / "static"
        if not static_dir.is_dir():
            warnings.append("static/ directory not found (React build may have failed)")
        elif not (static_dir / "index.html").exists():
            warnings.append("static/index.html not found (React build may have failed)")

        # Report warnings
        for warning in warnings:
            print(f"  ⚠ {warning}")

        if missing_files or missing_dirs:
            messages = []
            if missing_files:
                messages.append(f"Missing files: {', '.join(missing_files)}")
            if missing_dirs:
                messages.append(f"Missing directories: {', '.join(missing_dirs)}")
            raise ValidationError(
                f"Output validation failed. {'; '.join(messages)}"
            )

        print("  ✔ All required output files present")

    # ------------------------------------------------------------------
    # Data helpers
    # ------------------------------------------------------------------

    def _build_doc_data(self) -> Dict[str, Any]:
        """Build the documentation data dict for the React site.

        Converts the :class:`DocumentationIndex` into a JSON-serializable
        dict suitable for embedding in the React application.

        Returns
        -------
        dict
            The documentation data as a plain dict.
        """
        if self._index is None:
            return {}

        # Use Pydantic's model_dump for clean serialization
        try:
            return self._index.model_dump()
        except AttributeError:
            # Fallback for older Pydantic versions
            return self._index.dict()