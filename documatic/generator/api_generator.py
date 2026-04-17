"""FastAPI documentation server generator for Documatic.

This module takes a :class:`DocumentationIndex` (produced by the parser)
and generates a complete FastAPI application that serves both a structured
JSON API (for AI agents) and the React-based documentation UI.

Generated output structure::

    output_dir/
    ├── docs_server.py          # FastAPI application
    ├── requirements.txt        # Python dependencies
    ├── README.md               # Run instructions
    └── data/
        ├── documentation.json  # Full documentation index
        ├── search_index.json   # Flat search index
        ├── hierarchy.json      # Class inheritance tree
        └── stats.json          # Documentation statistics
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import jinja2

from documatic.parser.models import (
    AttributeInfo,
    ClassInfo,
    DocumentationIndex,
    FunctionInfo,
    ModuleInfo,
)


# ---------------------------------------------------------------------------
# Template environment
# ---------------------------------------------------------------------------

_TEMPLATE_DIR = Path(__file__).parent / "templates" / "api"


def _make_env() -> jinja2.Environment:
    """Create a Jinja2 environment rooted at the API template directory."""
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(str(_TEMPLATE_DIR)),
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    return env


# ---------------------------------------------------------------------------
# Data extraction helpers
# ---------------------------------------------------------------------------


def _docstring_to_dict(docstring: Any) -> Optional[Dict[str, Any]]:
    """Convert a Docstring model to a plain dict, or return None.

    Note: ``Docstring`` does not have a ``see_also`` field — that field
    lives on ``FunctionInfo`` and ``ClassInfo``.  The ``attributes``
    field is a ``Dict[str, str]``, not a list.
    """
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


def _source_to_dict(source: Any) -> Optional[Dict[str, Any]]:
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


def _return_info_to_dict(ret: Any) -> Optional[Dict[str, Any]]:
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


# ---------------------------------------------------------------------------
# Search index builder
# ---------------------------------------------------------------------------


def _build_search_index(index: DocumentationIndex) -> List[Dict[str, Any]]:
    """Build a flat search index from the DocumentationIndex.

    Each entry has:
        - kind: "module" | "class" | "function" | "method"
        - name: fully qualified dotted name
        - summary: short description (from docstring)
        - keywords: space-separated searchable text
    """
    entries: List[Dict[str, Any]] = []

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

    for cls_name, cls in index.classes.items():
        summary = cls.docstring.summary if cls.docstring else None
        keywords_parts = [cls_name, cls.name]
        if summary:
            keywords_parts.append(summary)
        if cls.docstring and cls.docstring.description:
            keywords_parts.append(cls.docstring.description[:200])
        for base in cls.bases:
            keywords_parts.append(base)
        for method in cls.methods:
            keywords_parts.append(method.qualname)
        for attr in cls.attributes:
            keywords_parts.append(attr.name)
        entries.append({
            "kind": "class",
            "name": cls_name,
            "summary": summary,
            "keywords": " ".join(keywords_parts),
        })

    for func_name, func in index.functions.items():
        summary = func.docstring.summary if func.docstring else None
        keywords_parts = [func_name, func.name]
        if summary:
            keywords_parts.append(summary)
        if func.docstring and func.docstring.description:
            keywords_parts.append(func.docstring.description[:200])
        for param in func.parameters:
            keywords_parts.append(param.name)
            if param.annotation:
                keywords_parts.append(param.annotation)
        if func.return_info and func.return_info.annotation:
            keywords_parts.append(func.return_info.annotation)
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
# Hierarchy builder
# ---------------------------------------------------------------------------


def _build_hierarchy(index: DocumentationIndex) -> Dict[str, Any]:
    """Build a class inheritance tree from the DocumentationIndex.

    Returns a nested dict with:
        - roots: list of root class trees
        - all_classes: sorted list of all class qualified names
        - inheritance_map: mapping of base class -> list of derived class names
    """
    inheritance_map: Dict[str, List[str]] = {}
    all_classes: List[str] = sorted(index.classes.keys())

    for cls_name, cls in index.classes.items():
        for base in cls.bases:
            if base not in inheritance_map:
                inheritance_map[base] = []
            inheritance_map[base].append(cls_name)

    # Find root classes (those with no bases or bases not in our index)
    roots = []
    for cls_name in sorted(index.classes.keys()):
        cls = index.classes[cls_name]
        if not cls.bases or all(b not in index.classes for b in cls.bases):
            roots.append(cls_name)

    def _build_tree(cls_name: str) -> Dict[str, Any]:
        children = inheritance_map.get(cls_name, [])
        cls = index.classes.get(cls_name)
        return {
            "name": cls_name,
            "summary": cls.docstring.summary if cls and cls.docstring else None,
            "children": [_build_tree(child) for child in sorted(children)],
        }

    tree = [_build_tree(root) for root in roots]

    return {
        "roots": tree,
        "all_classes": all_classes,
        "inheritance_map": {k: sorted(v) for k, v in sorted(inheritance_map.items())},
    }


# ---------------------------------------------------------------------------
# Statistics builder
# ---------------------------------------------------------------------------


def _build_stats(index: DocumentationIndex) -> Dict[str, Any]:
    """Build documentation statistics from the DocumentationIndex."""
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

    return {
        "project_name": index.project_name,
        "version": index.version,
        "module_count": len(index.modules),
        "class_count": len(index.classes),
        "function_count": len(index.functions),
        "attribute_count": sum(
            len(mod.attributes) + sum(len(cls.attributes) for cls in mod.classes)
            for mod in index.modules.values()
        ),
        "total_docstrings": total_docstrings,
        "packages": sorted(set(
            mod_name.split(".")[0]
            for mod_name in index.modules
            if "." in mod_name
        )),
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
# Main generator class
# ---------------------------------------------------------------------------


class APIGenerator:
    """Generate a FastAPI documentation server from a DocumentationIndex.

    Parameters
    ----------
    index : DocumentationIndex
        The parsed documentation index.
    output_dir : str | Path
        Directory where the generated server will be written.
    host : str
        Default host for the server (used in README).
    port : int
        Default port for the server (used in README).
    """

    def __init__(
        self,
        index: DocumentationIndex,
        output_dir: str | Path,
        host: str = "127.0.0.1",
        port: int = 8321,
    ) -> None:
        self.index = index
        self.output_dir = Path(output_dir).resolve()
        self.host = host
        self.port = port

    def generate(self) -> Path:
        """Generate all server files and return the output directory path."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        data_dir = self.output_dir / "data"
        data_dir.mkdir(parents=True, exist_ok=True)

        doc_data = self._build_documentation_data()
        search_index = _build_search_index(self.index)
        hierarchy = _build_hierarchy(self.index)
        stats = _build_stats(self.index)

        self._write_json(data_dir / "documentation.json", doc_data)
        self._write_json(data_dir / "search_index.json", search_index)
        self._write_json(data_dir / "hierarchy.json", hierarchy)
        self._write_json(data_dir / "stats.json", stats)

        self._render_server()
        self._write_requirements()
        self._write_readme()

        return self.output_dir

    def _build_documentation_data(self) -> Dict[str, Any]:
        """Build the full documentation data dict for JSON serialization."""
        modules_data = {}
        for mod_name, mod in self.index.modules.items():
            modules_data[mod_name] = _module_to_dict(mod)

        classes_data = {}
        for cls_name, cls in self.index.classes.items():
            classes_data[cls_name] = _class_to_dict(cls)

        functions_data = {}
        for func_name, func in self.index.functions.items():
            functions_data[func_name] = _function_to_dict(func)

        return {
            "project_name": self.index.project_name,
            "version": self.index.version,
            "modules": modules_data,
            "classes": classes_data,
            "functions": functions_data,
            "source_root": self.index.source_root,
            "parser_version": self.index.parser_version,
        }

    def _render_server(self) -> None:
        """Render the FastAPI server template and write it to disk."""
        env = _make_env()
        template = env.get_template("docs_server.py.j2")

        context = {
            "project_name": self.index.project_name,
            "version": self.index.version or "0.1.0",
            "host": self.host,
            "port": self.port,
        }

        rendered = template.render(**context)
        server_path = self.output_dir / "docs_server.py"
        server_path.write_text(rendered, encoding="utf-8")

    def _write_requirements(self) -> None:
        """Write requirements.txt."""
        content = (
            "# Auto-generated by Documatic\n"
            "fastapi>=0.104.0\n"
            "uvicorn[standard]>=0.24.0\n"
        )
        (self.output_dir / "requirements.txt").write_text(content, encoding="utf-8")

    def _write_readme(self) -> None:
        """Write README.md with run instructions."""
        content = f"""\
# {self.index.project_name} — Documentation Server

This directory contains an auto-generated FastAPI documentation server
created by [Documatic](https://github.com/nira/documatic).

## Quick Start

Install dependencies:

```bash
pip install -r requirements.txt
```

Start the server:

```bash
uvicorn docs_server:app --host {self.host} --port {self.port} --reload
```

Then open your browser to:

- **Interactive UI**: http://{self.host}:{self.port}/
- **API Documentation (Swagger)**: http://{self.host}:{self.port}/docs
- **API Documentation (ReDoc)**: http://{self.host}:{self.port}/redoc

## API Endpoints

All API endpoints are under the `/docs/api/` prefix:

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/docs/api/modules` | GET | List all documented modules |
| `/docs/api/modules/{{name}}` | GET | Get module details |
| `/docs/api/classes/{{name}}` | GET | Get class details |
| `/docs/api/functions/{{name}}` | GET | Get function/method details |
| `/docs/api/search?q=...` | GET | Full-text search across all docs |
| `/docs/api/hierarchy` | GET | Class inheritance tree |
| `/docs/api/stats` | GET | Documentation statistics |

## For AI Agents

This API is designed for AI agents to programmatically query documentation.
All responses are structured JSON with consistent schemas.
"""
        (self.output_dir / "README.md").write_text(content, encoding="utf-8")

    @staticmethod
    def _write_json(path: Path, data: Any) -> None:
        """Write data as formatted JSON to a file."""
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False, default=str)