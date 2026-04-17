"""Documatic parser engine — orchestrates Python source code parsing.

This module provides the :func:`parse_package` entry point which walks
a Python package directory, parses each ``.py`` file, and builds a
:class:`~documatic.parser.models.DocumentationIndex`.

It delegates the heavy lifting to :mod:`documatic.parser.python_parser`
(if available) which contains the AST-based parsing logic, otherwise
uses a built-in simplified parser.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from documatic.parser.models import (
    DocumentationIndex,
    ModuleInfo,
    PackageInfo,
)
from documatic.utils.config import DocumaticConfig


def _get_parser():
    """Get the PythonParser class, importing from the appropriate module."""
    try:
        from documatic.parser.python_parser import PythonParser
        return PythonParser
    except ImportError:
        return None


def parse_package(
    source_path: str | Path,
    config: Optional[DocumaticConfig] = None,
) -> DocumentationIndex:
    """Parse a Python package and return a :class:`DocumentationIndex`.

    This is the main entry point for the parser subsystem.  It discovers
    all ``.py`` files under *source_path*, parses their ASTs, extracts
    docstrings and type annotations, and assembles the results into a
    single :class:`DocumentationIndex`.

    Parameters
    ----------
    source_path : str | Path
        Path to the Python package or module to document.
    config : DocumaticConfig | None
        Configuration object.  If *None*, defaults are used.

    Returns
    -------
    DocumentationIndex
        The complete parsed documentation tree.

    Raises
    ------
    FileNotFoundError
        If *source_path* does not exist.
    """
    if config is None:
        config = DocumaticConfig()

    source = Path(source_path).resolve()

    if not source.exists():
        raise FileNotFoundError(f"Source path does not exist: {source}")

    project_name = config.project_name or source.name
    version = config.project_version or None

    # Try to use PythonParser for full AST parsing
    PythonParser = _get_parser()
    if PythonParser is not None:
        parser = PythonParser(
            project_name=project_name,
            source_root=source,
            version=version,
        )
        index = parser.parse()
    else:
        # Fallback to simplified parsing
        index = _parse_package_simple(source, project_name, version, config)

    # Apply visibility filtering if configured
    if not config.include_private:
        _filter_private_members(index)

    if not config.include_dunder:
        _filter_dunder_members(index)

    # Apply ignore patterns — remove modules that should be excluded
    if config.ignore_patterns:
        _apply_ignore_patterns(index, source, config)

    return index


def _parse_package_simple(
    source: Path,
    project_name: str,
    version: Optional[str],
    config: DocumaticConfig,
) -> DocumentationIndex:
    """Simplified package parser when PythonParser is not available.

    Walks the source tree and creates ModuleInfo objects for each .py file,
    but does not perform full AST parsing.
    """
    import ast

    modules: dict[str, ModuleInfo] = {}

    for py_file in sorted(source.rglob("*.py")):
        if "__pycache__" in py_file.parts:
            continue
        if not config.include_private and py_file.name.startswith("_") and not py_file.name.startswith("__"):
            continue

        rel_path = py_file.relative_to(source)
        parts = list(rel_path.with_suffix("").parts)
        if parts[-1] == "__init__":
            parts = parts[:-1]
        module_name = ".".join(parts) if parts else rel_path.with_suffix("").name

        # Try to extract basic docstring from the file
        docstring = None
        try:
            with open(py_file, "r", encoding="utf-8", errors="ignore") as f:
                source_code = f.read()
            tree = ast.parse(source_code)
            docstring = ast.get_docstring(tree)
        except (SyntaxError, UnicodeDecodeError):
            pass

        from documatic.parser.models import Docstring as DocstringModel

        ds = None
        if docstring:
            ds = DocstringModel(raw=docstring, summary=docstring.split("\n")[0] if docstring else None)

        modules[module_name] = ModuleInfo(
            name=module_name,
            file=str(rel_path),
            is_package=py_file.name == "__init__.py",
            docstring=ds,
        )

    index = DocumentationIndex(
        project_name=project_name,
        version=version,
        modules=modules,
        source_root=str(source),
    )

    # Build flat lookup tables
    for mod in modules.values():
        for cls in mod.classes:
            index.classes[cls.qualname] = cls
        for fn in mod.functions:
            index.functions[fn.qualname] = fn

    return index


def _filter_private_members(index: DocumentationIndex) -> None:
    """Remove private members (starting with single underscore) from the index.

    This modifies the index in place.
    """
    from documatic.parser.models import Visibility

    for mod_name, mod in list(index.modules.items()):
        mod.functions = [f for f in mod.functions if f.visibility != Visibility.PROTECTED]
        mod.classes = [c for c in mod.classes if c.visibility != Visibility.PROTECTED]
        mod.attributes = [a for a in mod.attributes if a.visibility != Visibility.PROTECTED]

        # Also filter methods and attributes inside classes
        for cls in mod.classes:
            cls.methods = [m for m in cls.methods if m.visibility != Visibility.PROTECTED]
            cls.attributes = [a for a in cls.attributes if a.visibility != Visibility.PROTECTED]
            cls.nested_classes = [nc for nc in cls.nested_classes if nc.visibility != Visibility.PROTECTED]

    # Remove from flat lookup tables too
    for name in list(index.functions.keys()):
        func = index.functions[name]
        if func.visibility == Visibility.PROTECTED:
            del index.functions[name]

    for name in list(index.classes.keys()):
        cls = index.classes[name]
        if cls.visibility == Visibility.PROTECTED:
            del index.classes[name]


def _filter_dunder_members(index: DocumentationIndex) -> None:
    """Remove __dunder__ members from the index.

    This modifies the index in place.
    """
    for mod_name, mod in index.modules.items():
        mod.functions = [f for f in mod.functions if not (f.name.startswith("__") and f.name.endswith("__"))]
        mod.attributes = [a for a in mod.attributes if not (a.name.startswith("__") and a.name.endswith("__"))]

        for cls in mod.classes:
            cls.methods = [m for m in cls.methods if not (m.name.startswith("__") and m.name.endswith("__"))]
            cls.attributes = [a for a in cls.attributes if not (a.name.startswith("__") and a.name.endswith("__"))]

    for name in list(index.functions.keys()):
        func = index.functions[name]
        if func.name.startswith("__") and func.name.endswith("__"):
            del index.functions[name]


def _apply_ignore_patterns(
    index: DocumentationIndex,
    source_root: Path,
    config: DocumaticConfig,
) -> None:
    """Remove modules from the index that match ignore patterns.

    This is a post-processing step that removes modules whose file paths
    match any of the configured ignore patterns.
    """
    import pathspec

    if not config.ignore_patterns:
        return

    spec = pathspec.PathSpec.from_lines("gitwildmatch", config.ignore_patterns)

    modules_to_remove = []
    for name, mod in index.modules.items():
        try:
            mod_path = Path(mod.file)
            if spec.match_file(str(mod_path)):
                modules_to_remove.append(name)
        except (ValueError, TypeError):
            pass

    for name in modules_to_remove:
        mod = index.modules.pop(name)
        # Also remove from the package tree
        _remove_module_from_package(index.root_package, name)
        # Remove classes and functions that belonged to this module
        for cls in mod.classes:
            index.classes.pop(cls.qualname, None)
        for fn in mod.functions:
            index.functions.pop(fn.qualname, None)


def _remove_module_from_package(
    pkg: Optional[PackageInfo],
    module_name: str,
) -> bool:
    """Remove a module from the package tree by name.

    Returns True if the module was found and removed.
    """
    if pkg is None:
        return False

    # Check root_module
    if pkg.root_module and pkg.root_module.name == module_name:
        pkg.root_module = None
        return True

    # Check submodules
    for i, mod in enumerate(pkg.submodules):
        if mod.name == module_name:
            pkg.submodules.pop(i)
            return True

    # Recurse into sub_packages
    for sub in pkg.sub_packages:
        if _remove_module_from_package(sub, module_name):
            return True

    return False