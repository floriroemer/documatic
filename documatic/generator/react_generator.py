"""React documentation site generator for Documatic.

This module takes a DocumentationIndex and produces a fully functional
React + Vite + TailwindCSS static documentation site. The site is built
with npm and the resulting static assets are placed in the output directory.

The generator uses Jinja2 templates stored in the ``templates/react/``
directory. The documentation data is serialised to JSON and embedded in
the React project as a JS module.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional

import jinja2

from documatic.parser.models import DocumentationIndex
from documatic.utils.config import DocumaticConfig


# ── Template directory ──────────────────────────────────────────────────────

_TEMPLATE_DIR = Path(__file__).parent / "templates" / "react"


class ReactGenerator:
    """Generate a React-based documentation site from a DocumentationIndex.

    Parameters
    ----------
    index : DocumentationIndex
        The parsed documentation data.
    config : DocumaticConfig
        Generator configuration (output path, project metadata, etc.).
    """

    def __init__(self, index: DocumentationIndex, config: DocumaticConfig) -> None:
        self.index = index
        self.config = config
        self._jinja_env = jinja2.Environment(
            loader=jinja2.FileSystemLoader(str(_TEMPLATE_DIR)),
            keep_trailing_newline=True,
            autoescape=False,  # We're generating JS/JSON, not HTML
        )

    # ── Public API ──────────────────────────────────────────────────────────

    def generate(self) -> str:
        """Generate the React documentation site.

        Returns
        -------
        str
            Absolute path to the output directory containing the built site.
        """
        output_dir = self.config.output
        output_dir.mkdir(parents=True, exist_ok=True)

        # 1. Create a temporary React project directory
        project_dir = output_dir / "_react_project"
        if project_dir.exists():
            shutil.rmtree(project_dir)
        project_dir.mkdir(parents=True)

        # 2. Render templates into the project directory
        self._render_project(project_dir)

        # 3. Install dependencies and build
        self._build_project(project_dir)

        # 4. Copy built assets to output/static/
        static_dir = output_dir / "static"
        if static_dir.exists():
            shutil.rmtree(static_dir)

        dist_dir = project_dir / "dist"
        if dist_dir.exists():
            shutil.copytree(dist_dir, static_dir)
        else:
            # If build failed, at least copy the source
            static_dir.mkdir(exist_ok=True)
            self._copy_dir(project_dir, static_dir)

        # 5. Clean up the temporary project directory
        try:
            shutil.rmtree(project_dir)
        except OSError:
            pass

        return str(static_dir.resolve())

    # ── Template rendering ─────────────────────────────────────────────────

    def _build_doc_data(self) -> Dict[str, Any]:
        """Build the documentation data dict with config metadata merged in.

        The DocumentationIndex contains parsed code data, but the React
        site also needs project-level metadata from the config (description,
        author, URL, etc.).  This method merges both sources.
        """
        data = self.index.model_dump()

        # Merge config-level metadata into the top-level docData object
        # so the React templates can access them via docData.project_description, etc.
        if self.config.project_name and not data.get("project_name"):
            data["project_name"] = self.config.project_name
        if self.config.project_version:
            data["version"] = self.config.project_version
        data["project_description"] = self.config.project_description or ""
        data["project_author"] = self.config.project_author or ""
        data["project_url"] = self.config.project_url or ""

        return data

    def _render_project(self, project_dir: Path) -> None:
        """Render all Jinja2 templates and copy static files to project_dir."""
        # Build the documentation data with config metadata merged in
        doc_data_python = self._build_doc_data()
        doc_json_compact = json.dumps(doc_data_python, ensure_ascii=False)

        # Template context
        context: Dict[str, Any] = {
            "project_name": self.config.project_name or self.index.project_name,
            "project_slug": self._slugify(self.config.project_name or self.index.project_name),
            "version": self.config.project_version or self.index.version or "0.0.0",
            "project_description": self.config.project_description or "",
            "project_author": self.config.project_author or "",
            "project_url": self.config.project_url or "",
            "doc_json": doc_json_compact,
            "index": self.index,
        }

        # Walk the template directory and render each file
        for template_path in _TEMPLATE_DIR.rglob("*"):
            if template_path.is_dir():
                continue

            # Compute relative path
            rel_path = template_path.relative_to(_TEMPLATE_DIR)

            # Determine output path
            output_path = project_dir / rel_path

            # Check if this is a Jinja2 template (ends with a known extension)
            # Some files like images should be copied as-is
            ext = template_path.suffix.lower()
            is_binary = ext in {
                ".png", ".jpg", ".jpeg", ".gif", ".ico", ".svg",
                ".woff", ".woff2", ".ttf", ".eot", ".otf",
                ".webp", ".webm", ".mp4",
            }

            if is_binary:
                # Copy binary files as-is
                output_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(template_path, output_path)
            elif ext in (".json", ".js", ".jsx", ".html", ".css", ".ts", ".tsx", ".md"):
                # Render as Jinja2 template
                template_rel = str(rel_path).replace("\\", "/")
                try:
                    template = self._jinja_env.get_template(template_rel)
                    rendered = template.render(**context)
                    output_path.parent.mkdir(parents=True, exist_ok=True)
                    output_path.write_text(rendered, encoding="utf-8")
                except jinja2.TemplateNotFound:
                    # If Jinja2 can't find it, just copy it
                    output_path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(template_path, output_path)
            else:
                # Copy other files as-is
                output_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(template_path, output_path)

    # ── Build ───────────────────────────────────────────────────────────────

    def _build_project(self, project_dir: Path) -> None:
        """Run npm install and npm run build."""
        # Check for npm
        npm_path = shutil.which("npm")
        if npm_path is None:
            print(
                "[documatic] Warning: npm not found. Skipping React build. "
                "The source project is available but static assets were not built.",
                file=sys.stderr,
            )
            return

        # npm install
        print("[documatic] Installing npm dependencies...", file=sys.stderr)
        install_result = subprocess.run(
            [npm_path, "install"],
            cwd=str(project_dir),
            capture_output=True,
            text=True,
            timeout=300,
        )
        if install_result.returncode != 0:
            print(
                f"[documatic] npm install failed:\n{install_result.stderr}",
                file=sys.stderr,
            )
            return

        # npm run build
        print("[documatic] Building React site...", file=sys.stderr)
        build_result = subprocess.run(
            [npm_path, "run", "build"],
            cwd=str(project_dir),
            capture_output=True,
            text=True,
            timeout=300,
        )
        if build_result.returncode != 0:
            print(
                f"[documatic] npm build failed:\n{build_result.stderr}",
                file=sys.stderr,
            )
            return

        print("[documatic] React site built successfully.", file=sys.stderr)

    # ── Helpers ─────────────────────────────────────────────────────────────

    @staticmethod
    def _slugify(name: str) -> str:
        """Convert a project name to a valid npm package slug."""
        slug = name.lower()
        slug = "".join(c if c.isalnum() or c == "-" else "-" for c in slug)
        slug = "-".join(part for part in slug.split("-") if part)
        return slug or "documatic-docs"

    @staticmethod
    def _copy_dir(src: Path, dst: Path) -> None:
        """Copy a directory tree, overwriting existing files."""
        for item in src.rglob("*"):
            if item.is_dir():
                continue
            rel = item.relative_to(src)
            target = dst / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)


# ── Convenience function ────────────────────────────────────────────────────

def generate_react_site(index: DocumentationIndex, config: DocumaticConfig) -> str:
    """Generate a React documentation site.

    This is the main entry point called by the build pipeline.

    Parameters
    ----------
    index : DocumentationIndex
        The parsed documentation data.
    config : DocumaticConfig
        Generator configuration.

    Returns
    -------
    str
        Absolute path to the output directory.
    """
    generator = ReactGenerator(index, config)
    return generator.generate()