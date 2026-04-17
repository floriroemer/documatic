"""Documatic HTML generator — produces static HTML documentation.

This module provides the :func:`generate_html` entry point which takes
a :class:`~documatic.parser.models.DocumentationIndex` and renders it
as a set of HTML pages using Jinja2 templates.

Generated output structure::

    output_dir/
    ├── index.html              # Project overview / landing page
    ├── search.html             # Full-text search page
    ├── modules/
    │   └── {module_name}.html  # Per-module detail pages
    ├── classes/
    │   └── {class_name}.html   # Per-class detail pages
    ├── functions/
    │   └── {func_name}.html    # Per-function detail pages
    └── static/
        └── (CSS/JS assets)
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any, Dict, List

import jinja2

from documatic.parser.models import (
    AttributeInfo,
    ClassInfo,
    DocumentationIndex,
    FunctionInfo,
    ModuleInfo,
)
from documatic.utils.config import DocumaticConfig


# ---------------------------------------------------------------------------
# Template environment
# ---------------------------------------------------------------------------

_TEMPLATE_DIR = Path(__file__).parent / "templates" / "html"


def _make_env() -> jinja2.Environment:
    """Create a Jinja2 environment rooted at the HTML template directory."""
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(str(_TEMPLATE_DIR)),
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
        autoescape=jinja2.select_autoescape(["html"]),
    )
    return env


# ---------------------------------------------------------------------------
# Data extraction helpers (for template context)
# ---------------------------------------------------------------------------


def _docstring_to_dict(docstring: Any) -> Dict[str, Any] | None:
    """Convert a Docstring model to a plain dict, or return None."""
    if docstring is None:
        return None
    return {
        "raw": docstring.raw,
        "summary": docstring.summary,
        "description": docstring.description,
        "params": docstring.params,
        "returns": docstring.returns,
        "return_type": docstring.return_type,
        "raises": [
            {"exception": r.exception, "description": r.description}
            for r in docstring.raises
        ] if docstring.raises else [],
        "examples": [
            {"title": e.title, "code": e.code, "language": e.language}
            for e in docstring.examples
        ] if docstring.examples else [],
        "attributes": docstring.attributes if docstring.attributes else {},
        "cross_refs": [
            {
                "role": cr.role.value if hasattr(cr.role, "value") else str(cr.role),
                "target": cr.target,
                "raw_text": cr.raw_text,
            }
            for cr in docstring.cross_refs
        ] if docstring.cross_refs else [],
    }


def _source_to_dict(source: Any) -> Dict[str, Any] | None:
    """Convert a SourceLocation model to a plain dict."""
    if source is None:
        return None
    return {
        "file": source.file,
        "line_start": source.line_start,
        "line_end": source.line_end,
    }


def _parameter_to_dict(param: Any) -> Dict[str, Any]:
    """Convert a Parameter model to a plain dict."""
    result: Dict[str, Any] = {
        "name": param.name,
        "annotation": param.annotation,
        "default": param.default,
        "kind": param.kind.value if hasattr(param.kind, "value") else str(param.kind),
    }
    if hasattr(param, "description") and param.description is not None:
        result["description"] = param.description
    return result


def _return_info_to_dict(ret: Any) -> Dict[str, Any] | None:
    """Convert a ReturnInfo model to a plain dict."""
    if ret is None:
        return None
    return {
        "annotation": ret.annotation,
        "description": ret.description,
    }


def _decorator_to_dict(dec: Any) -> Dict[str, Any]:
    """Convert a DecoratorInfo model to a plain dict."""
    return {
        "name": dec.name,
        "args": dec.args,
        "kind": dec.kind.value if hasattr(dec.kind, "value") else str(dec.kind),
    }


def _see_also_to_dict(ref: Any) -> Dict[str, Any]:
    """Convert a SeeAlsoDoc reference to a plain dict."""
    if isinstance(ref, dict):
        return ref
    return {
        "target": getattr(ref, "target", str(ref)),
        "description": getattr(ref, "description", None),
    }


def _attribute_to_dict(attr: AttributeInfo) -> Dict[str, Any]:
    """Convert an AttributeInfo model to a plain dict."""
    result: Dict[str, Any] = {
        "name": attr.name,
        "annotation": attr.annotation,
        "default": attr.default,
        "visibility": attr.visibility.value if hasattr(attr.visibility, "value") else str(attr.visibility),
        "docstring": _docstring_to_dict(attr.docstring),
        "source": _source_to_dict(attr.source),
    }
    if hasattr(attr, "qualname") and attr.qualname:
        result["qualname"] = attr.qualname
    return result


def _function_to_dict(func: FunctionInfo) -> Dict[str, Any]:
    """Convert a FunctionInfo model to a plain dict."""
    result: Dict[str, Any] = {
        "name": func.name,
        "qualname": func.qualname,
        "parameters": [_parameter_to_dict(p) for p in func.parameters],
        "return_info": _return_info_to_dict(func.return_info),
        "decorators": [_decorator_to_dict(d) for d in func.decorators],
        "docstring": _docstring_to_dict(func.docstring),
        "visibility": func.visibility.value if hasattr(func.visibility, "value") else str(func.visibility),
        "is_async": func.is_async,
        "is_generator": func.is_generator,
        "parent_class": func.parent_class,
        "source": _source_to_dict(func.source),
    }
    if hasattr(func, "is_abstract"):
        result["is_abstract"] = func.is_abstract
    if hasattr(func, "source_code") and func.source_code is not None:
        result["source_code"] = func.source_code
    if hasattr(func, "see_also") and func.see_also:
        result["see_also"] = [_see_also_to_dict(s) for s in func.see_also]
    if hasattr(func, "overrides") and func.overrides is not None:
        result["overrides"] = func.overrides
    return result


def _class_to_dict(cls: ClassInfo) -> Dict[str, Any]:
    """Convert a ClassInfo model to a plain dict."""
    result: Dict[str, Any] = {
        "name": cls.name,
        "qualname": cls.qualname,
        "bases": cls.bases,
        "docstring": _docstring_to_dict(cls.docstring),
        "methods": [_function_to_dict(m) for m in cls.methods],
        "attributes": [_attribute_to_dict(a) for a in cls.attributes],
        "nested_classes": [_class_to_dict(nc) for nc in cls.nested_classes],
        "decorators": [_decorator_to_dict(d) for d in cls.decorators],
        "visibility": cls.visibility.value if hasattr(cls.visibility, "value") else str(cls.visibility),
        "is_abstract": cls.is_abstract,
        "inherited_members": cls.inherited_members,
        "source": _source_to_dict(cls.source),
    }
    if hasattr(cls, "source_code") and cls.source_code is not None:
        result["source_code"] = cls.source_code
    if hasattr(cls, "see_also") and cls.see_also:
        result["see_also"] = [_see_also_to_dict(s) for s in cls.see_also]
    return result


def _module_to_dict(mod: ModuleInfo) -> Dict[str, Any]:
    """Convert a ModuleInfo model to a plain dict."""
    result: Dict[str, Any] = {
        "name": mod.name,
        "file": mod.file,
        "is_package": mod.is_package,
        "docstring": _docstring_to_dict(mod.docstring),
        "functions": [_function_to_dict(f) for f in mod.functions],
        "classes": [_class_to_dict(c) for c in mod.classes],
        "attributes": [_attribute_to_dict(a) for a in mod.attributes],
        "source": _source_to_dict(mod.source),
    }
    if hasattr(mod, "submodules") and mod.submodules:
        result["submodules"] = mod.submodules
    return result


def _build_search_data(index: DocumentationIndex) -> List[Dict[str, Any]]:
    """Build a flat search index for client-side search."""
    entries: List[Dict[str, Any]] = []

    # Modules
    for mod_name, mod in index.modules.items():
        summary = mod.docstring.summary if mod.docstring else None
        keywords_parts = [mod_name]
        if summary:
            keywords_parts.append(summary)
        entries.append({
            "kind": "module",
            "name": mod_name,
            "summary": summary,
            "keywords": " ".join(keywords_parts),
        })

    # Classes
    for cls_name, cls in index.classes.items():
        summary = cls.docstring.summary if cls.docstring else None
        keywords_parts = [cls_name, cls.name]
        if summary:
            keywords_parts.append(summary)
        for base in cls.bases:
            keywords_parts.append(base)
        for method in cls.methods:
            keywords_parts.append(method.qualname)
        entries.append({
            "kind": "class",
            "name": cls_name,
            "summary": summary,
            "keywords": " ".join(keywords_parts),
        })

    # Functions
    for func_name, func in index.functions.items():
        summary = func.docstring.summary if func.docstring else None
        keywords_parts = [func_name, func.name]
        if summary:
            keywords_parts.append(summary)
        for param in func.parameters:
            keywords_parts.append(param.name)
            if param.annotation:
                keywords_parts.append(param.annotation)
        kind = "method" if func.parent_class else "function"
        entry: Dict[str, Any] = {
            "kind": kind,
            "name": func_name,
            "summary": summary,
            "keywords": " ".join(keywords_parts),
        }
        if func.parent_class:
            entry["parent_class"] = func.parent_class
        entries.append(entry)

    return entries


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------


def generate_html(
    index: DocumentationIndex,
    config: DocumaticConfig,
) -> str:
    """Generate HTML documentation from a parsed :class:`DocumentationIndex`.

    Parameters
    ----------
    index : DocumentationIndex
        The parsed documentation tree.
    config : DocumaticConfig
        Configuration controlling output paths and theming.

    Returns
    -------
    str
        The absolute path to the generated documentation directory.
    """
    output_dir = config.output
    output_dir.mkdir(parents=True, exist_ok=True)

    env = _make_env()

    # Build shared template context
    context = _build_base_context(index, config)

    # ── Render index page ──
    _render_page(env, "index.html", output_dir / "index.html", context)

    # ── Render search page ──
    search_data = _build_search_data(index)
    search_context = {**context, "search_data_json": json.dumps(search_data, ensure_ascii=False)}
    _render_page(env, "search.html", output_dir / "search.html", search_context)

    # ── Render module pages ──
    modules_dir = output_dir / "modules"
    modules_dir.mkdir(exist_ok=True)
    for module_name, module_info in index.modules.items():
        mod_dict = _module_to_dict(module_info)
        mod_context = {**context, "module": mod_dict}
        # Sanitize module name for file path
        safe_name = module_name.replace(".", "/")
        # Create parent directories for nested modules
        mod_path = modules_dir / f"{safe_name}.html"
        mod_path.parent.mkdir(parents=True, exist_ok=True)
        _render_page(env, "module.html", mod_path, mod_context)

    # ── Render class pages ──
    classes_dir = output_dir / "classes"
    classes_dir.mkdir(exist_ok=True)
    for cls_name, cls_info in index.classes.items():
        cls_dict = _class_to_dict(cls_info)
        cls_context = {**context, "cls": cls_dict}
        safe_name = cls_name.replace(".", "/")
        cls_path = classes_dir / f"{safe_name}.html"
        cls_path.parent.mkdir(parents=True, exist_ok=True)
        _render_page(env, "class.html", cls_path, cls_context)

    # ── Render function pages ──
    functions_dir = output_dir / "functions"
    functions_dir.mkdir(exist_ok=True)
    for func_name, func_info in index.functions.items():
        func_dict = _function_to_dict(func_info)
        func_context = {**context, "func": func_dict}
        safe_name = func_name.replace(".", "/")
        func_path = functions_dir / f"{safe_name}.html"
        func_path.parent.mkdir(parents=True, exist_ok=True)
        _render_page(env, "function.html", func_path, func_context)

    # ── Copy static assets ──
    _copy_static_assets(output_dir)

    # ── Write search index JSON for API use ──
    _write_search_json(output_dir, search_data)

    return str(output_dir)


# ---------------------------------------------------------------------------
# Context builders
# ---------------------------------------------------------------------------


def _build_base_context(index: DocumentationIndex, config: DocumaticConfig) -> Dict[str, Any]:
    """Build the base template context shared across all pages."""
    # Count docstrings
    total_docstrings = 0
    for mod in index.modules.values():
        if mod.docstring and mod.docstring.raw:
            total_docstrings += 1
        for fn in mod.functions:
            if fn.docstring and fn.docstring.raw:
                total_docstrings += 1
        for cls in mod.classes:
            total_docstrings += _count_class_docstrings(cls)
        for attr in mod.attributes:
            if attr.docstring and attr.docstring.raw:
                total_docstrings += 1

    # Build module data for sidebar
    modules_data = {}
    for mod_name, mod in index.modules.items():
        modules_data[mod_name] = _module_to_dict(mod)

    return {
        "project_name": config.project_name or index.project_name,
        "version": config.project_version or index.version or "",
        "project_description": config.project_description,
        "project_author": config.project_author,
        "project_url": config.project_url,
        "modules": modules_data,
        "classes": {cls_name: _class_to_dict(cls) for cls_name, cls in index.classes.items()},
        "functions": {func_name: _function_to_dict(func) for func_name, func in index.functions.items()},
        "module_names": sorted(index.modules.keys()),
        "class_names": sorted(index.classes.keys()),
        "function_names": sorted(index.functions.keys()),
        "module_count": len(index.modules),
        "class_count": len(index.classes),
        "function_count": len(index.functions),
        "docstring_count": total_docstrings,
    }


def _count_class_docstrings(cls: ClassInfo) -> int:
    """Recursively count docstrings in a class."""
    count = 0
    if cls.docstring and cls.docstring.raw:
        count += 1
    for method in cls.methods:
        if method.docstring and method.docstring.raw:
            count += 1
    for attr in cls.attributes:
        if attr.docstring and attr.docstring.raw:
            count += 1
    for nested in cls.nested_classes:
        count += _count_class_docstrings(nested)
    return count


# ---------------------------------------------------------------------------
# Page rendering
# ---------------------------------------------------------------------------


def _render_page(
    env: jinja2.Environment,
    template_name: str,
    output_path: Path,
    context: Dict[str, Any],
) -> None:
    """Render a Jinja2 template and write it to disk."""
    template = env.get_template(template_name)
    # Disable autoescape for our custom templates since we control the content
    rendered = template.render(**context)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(rendered, encoding="utf-8")


# ---------------------------------------------------------------------------
# Static assets
# ---------------------------------------------------------------------------


def _copy_static_assets(output_dir: Path) -> None:
    """Copy static CSS/JS assets to the output directory.

    Since our templates embed all CSS inline, we only create a minimal
    static directory for any future assets.
    """
    static_dir = output_dir / "static"
    static_dir.mkdir(exist_ok=True)

    # Write a minimal favicon.svg
    favicon = static_dir / "favicon.svg"
    if not favicon.exists():
        favicon.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
            '<rect width="32" height="32" rx="6" fill="#2563eb"/>'
            '<path d="M8 8h4v16H8V8zm6 0h4v16h-4V8zm6 0h4v16h-4V8z" fill="white" opacity="0.9"/>'
            '</svg>',
            encoding="utf-8",
        )


def _write_search_json(output_dir: Path, search_data: List[Dict[str, Any]]) -> None:
    """Write the search index as a standalone JSON file for the API."""
    data_dir = output_dir / "static"
    data_dir.mkdir(exist_ok=True)
    search_path = data_dir / "search_index.json"
    search_path.write_text(
        json.dumps(search_data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )