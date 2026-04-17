"""
Documatic generators — transform parsed documentation into output formats.

Available generators:

- :class:`APIGenerator` — FastAPI documentation server
- :class:`ReactGenerator` — React + Vite + TailwindCSS static site
"""

from documatic.generator.api_generator import APIGenerator
from documatic.generator.react_generator import ReactGenerator, generate_react_site

__all__ = ["APIGenerator", "ReactGenerator", "generate_react_site"]