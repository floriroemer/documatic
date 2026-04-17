"""Documatic bundler — assembles the final documentation output.

The bundler takes the outputs from the parser, React generator, and
API generator and combines them into a single, deployable directory.

Public API
----------
Bundler : class
    Orchestrates the full build pipeline and assembles the output.
"""

from documatic.bundler.bundler import Bundler

__all__ = ["Bundler"]