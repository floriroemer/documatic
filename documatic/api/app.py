"""Documatic API — FastAPI application for live documentation preview.

This module creates and configures the FastAPI application that serves
the interactive documentation viewer.  It provides:

- A structured JSON API for querying documentation data
- Live reparse-on-demand via the ``/api/rebuild`` endpoint
- Full-text search across all documented entities
- Module, class, and function detail endpoints
- Static file serving for the generated HTML documentation

The API leverages Pydantic's built-in serialization where possible
(``model_dump()``) and falls back to manual conversion for nested
structures that need flattening.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from documatic.parser.models import (
    AttributeInfo,
    ClassInfo,
    DocumentationIndex,
    FunctionInfo,
    ModuleInfo,
)
from documatic.utils.config import DocumaticConfig


# ---------------------------------------------------------------------------
# Data extraction helpers
# ---------------------------------------------------------------------------


def _docstring_to_dict(docstring: Any) -> Optional[Dict[str, Any]]:
    """Convert a Docstring model to a plain dict, or return None.

    Note: ``Docstring.see_also`` does not exist — that field lives on
    ``FunctionInfo`` and ``ClassInfo``.  The ``attributes`` field is a
    ``Dict[str, str]``, not a list.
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
    # Optional fields that may not always be present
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
# Application state
# ---------------------------------------------------------------------------


class _AppState:
    """Mutable application state holding the parsed documentation index.

    Thread-safe via a lock so that concurrent requests don't race with
    a rebuild.
    """

    def __init__(self) -> None:
        self.index: Optional[DocumentationIndex] = None
        self.config: Optional[DocumaticConfig] = None
        self._lock = threading.Lock()

    def set_index(self, index: DocumentationIndex) -> None:
        with self._lock:
            self.index = index

    def get_index(self) -> DocumentationIndex:
        with self._lock:
            if self.index is None:
                raise HTTPException(
                    status_code=503,
                    detail="Documentation index not available. Try /api/rebuild to parse.",
                )
            return self.index


_app_state = _AppState()


# ---------------------------------------------------------------------------
# Search helper
# ---------------------------------------------------------------------------


def _search_docs(
    index: DocumentationIndex,
    query: str,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    """Perform a full-text search across all documented entities.

    Matches case-insensitively against qualified names, short names,
    and docstring summaries/descriptions.
    """
    q = query.lower().strip()
    if not q:
        return []

    results: List[Dict[str, Any]] = []
    terms = q.split()

    # Search modules
    for mod_name, mod in index.modules.items():
        score = 0
        summary = mod.docstring.summary if mod.docstring else ""
        full_text = f"{mod_name} {summary}".lower()
        for term in terms:
            if term in mod_name.lower():
                score += 10
            elif term in full_text:
                score += 3
        if score > 0:
            results.append({
                "kind": "module",
                "name": mod_name,
                "summary": mod.docstring.summary if mod.docstring else None,
                "score": score,
            })

    # Search classes
    for cls_name, cls in index.classes.items():
        score = 0
        summary = cls.docstring.summary if cls.docstring else ""
        full_text = f"{cls_name} {cls.name} {summary}".lower()
        for term in terms:
            if term == cls.name.lower():
                score += 15
            elif term in cls_name.lower():
                score += 10
            elif term in full_text:
                score += 3
        if score > 0:
            results.append({
                "kind": "class",
                "name": cls_name,
                "summary": cls.docstring.summary if cls.docstring else None,
                "score": score,
            })

    # Search functions
    for func_name, func in index.functions.items():
        score = 0
        summary = func.docstring.summary if func.docstring else ""
        full_text = f"{func_name} {func.name} {summary}".lower()
        kind = "method" if func.parent_class else "function"
        for term in terms:
            if term == func.name.lower():
                score += 15
            elif term in func_name.lower():
                score += 10
            elif term in full_text:
                score += 3
        if score > 0:
            entry: Dict[str, Any] = {
                "kind": kind,
                "name": func_name,
                "summary": func.docstring.summary if func.docstring else None,
                "score": score,
            }
            if func.parent_class:
                entry["parent_class"] = func.parent_class
            results.append(entry)

    # Sort by score descending, then by name
    results.sort(key=lambda r: (-r["score"], r["name"]))
    return results[:limit]


def _match_qualname(
    lookup: Dict[str, Any],
    name: str,
) -> Optional[Any]:
    """Find an entry by exact qualname or by fuzzy suffix match.

    For example, searching for 'Foo' will match 'mypackage.mymod.Foo'.
    """
    if name in lookup:
        return lookup[name]
    # Try suffix match (e.g. 'Foo' matches 'pkg.mod.Foo')
    matches = [k for k in lookup if k.endswith(f".{name}") or k == name]
    if len(matches) == 1:
        return lookup[matches[0]]
    if len(matches) > 1:
        matches.sort(key=len)
        return lookup[matches[0]]
    return None


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------


def create_app(config: Optional[DocumaticConfig] = None) -> FastAPI:
    """Create and configure the FastAPI application.

    Parameters
    ----------
    config : DocumaticConfig | None
        Configuration object.  If *None*, defaults are used.

    Returns
    -------
    FastAPI
        The configured application instance.
    """
    if config is None:
        config = DocumaticConfig()

    app = FastAPI(
        title="Documatic",
        description="Interactive Python documentation viewer with structured API for AI agents",
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # ── Store config on the app state ──
    app.state.config = config
    _app_state.config = config

    # ── Try to parse the package immediately ──
    try:
        _reparse(app)
    except Exception:
        # If initial parse fails, the app starts anyway;
        # users can hit /api/rebuild to retry.
        pass

    # ── CORS middleware ──
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Register routes ──
    _register_routes(app)

    # ── Mount static files ──
    _mount_static(app)

    return app


# ---------------------------------------------------------------------------
# Reparse helper
# ---------------------------------------------------------------------------


def _reparse(app: FastAPI) -> DocumentationIndex:
    """Re-parse the source package and update the application state.

    This is called on startup and when the ``/api/rebuild`` endpoint is hit.
    """
    from documatic.parser.engine import parse_package

    config: DocumaticConfig = app.state.config
    index = parse_package(config.source_path, config)
    _app_state.set_index(index)
    return index


# ---------------------------------------------------------------------------
# Route registration
# ---------------------------------------------------------------------------


def _register_routes(app: FastAPI) -> None:
    """Register API routes on the application."""

    @app.get("/", tags=["Root"])
    async def root():
        """Root endpoint — returns API status and project metadata."""
        try:
            index = _app_state.get_index()
            return {
                "message": "Documatic API is running",
                "version": "0.1.0",
                "project": index.project_name,
                "project_version": index.version,
                "modules": len(index.modules),
                "classes": len(index.classes),
                "functions": len(index.functions),
            }
        except HTTPException:
            return {
                "message": "Documatic API is running (no index loaded)",
                "version": "0.1.0",
                "hint": "Use POST /api/rebuild to parse a package",
            }

    # ── Modules ──

    @app.get("/api/modules", tags=["Modules"])
    async def list_modules():
        """List all documented modules.

        Returns a summary for each module including name, docstring summary,
        and counts of contained classes, functions, and attributes.
        """
        index = _app_state.get_index()
        modules = []
        for mod_name, mod in index.modules.items():
            modules.append({
                "name": mod_name,
                "is_package": mod.is_package,
                "summary": mod.docstring.summary if mod.docstring else None,
                "num_classes": len(mod.classes),
                "num_functions": len(mod.functions),
                "num_attributes": len(mod.attributes),
            })
        return {"modules": modules, "count": len(modules)}

    @app.get("/api/modules/{module_name:path}", tags=["Modules"])
    async def get_module(module_name: str):
        """Get detailed documentation for a specific module.

        Parameters
        ----------
        module_name : str
            The qualified module name (e.g. 'mypackage.submodule').
        """
        index = _app_state.get_index()
        mod = index.get_module(module_name)
        if mod is None:
            raise HTTPException(status_code=404, detail=f"Module not found: {module_name}")
        return _module_to_dict(mod)

    # ── Classes ──

    @app.get("/api/classes", tags=["Classes"])
    async def list_classes():
        """List all documented classes.

        Returns a summary for each class including name, bases, and docstring.
        """
        index = _app_state.get_index()
        classes = []
        for cls_name, cls in index.classes.items():
            classes.append({
                "name": cls_name,
                "bases": cls.bases,
                "summary": cls.docstring.summary if cls.docstring else None,
                "num_methods": len(cls.methods),
                "num_attributes": len(cls.attributes),
                "is_abstract": cls.is_abstract,
            })
        return {"classes": classes, "count": len(classes)}

    @app.get("/api/classes/{class_name:path}", tags=["Classes"])
    async def get_class(class_name: str):
        """Get detailed documentation for a specific class.

        Parameters
        ----------
        class_name : str
            The qualified class name (e.g. 'mypackage.MyClass' or 'MyClass').
        """
        index = _app_state.get_index()
        cls = _match_qualname(index.classes, class_name)
        if cls is None:
            raise HTTPException(status_code=404, detail=f"Class not found: {class_name}")
        return _class_to_dict(cls)

    # ── Functions ──

    @app.get("/api/functions", tags=["Functions"])
    async def list_functions():
        """List all documented functions and methods.

        Returns a summary for each function including name, signature, and docstring.
        """
        index = _app_state.get_index()
        functions = []
        for func_name, func in index.functions.items():
            functions.append({
                "name": func_name,
                "short_name": func.name,
                "parent_class": func.parent_class,
                "summary": func.docstring.summary if func.docstring else None,
                "is_async": func.is_async,
                "kind": "method" if func.parent_class else "function",
            })
        return {"functions": functions, "count": len(functions)}

    @app.get("/api/functions/{func_name:path}", tags=["Functions"])
    async def get_function(func_name: str):
        """Get detailed documentation for a specific function or method.

        Parameters
        ----------
        func_name : str
            The qualified function name (e.g. 'mypackage.my_func' or 'my_func').
        """
        index = _app_state.get_index()
        func = _match_qualname(index.functions, func_name)
        if func is None:
            raise HTTPException(status_code=404, detail=f"Function not found: {func_name}")
        return _function_to_dict(func)

    # ── Search ──

    @app.get("/api/search", tags=["Search"])
    async def search(
        q: str = Query(..., description="Search query string"),
        limit: int = Query(default=50, ge=1, le=200, description="Maximum results to return"),
    ):
        """Full-text search across all documentation.

        Searches module names, class names, function names, docstrings,
        and keywords. Returns ranked results with relevance scores.
        """
        index = _app_state.get_index()
        results = _search_docs(index, q, limit=limit)
        # Remove scores from the public response (internal detail)
        clean_results = [
            {k: v for k, v in r.items() if k != "score"}
            for r in results
        ]
        return {
            "query": q,
            "count": len(clean_results),
            "results": clean_results,
        }

    # ── Hierarchy ──

    @app.get("/api/hierarchy", tags=["Hierarchy"])
    async def get_hierarchy():
        """Get the class inheritance tree.

        Returns a nested structure showing the complete class hierarchy,
        with base classes and their derived classes.
        """
        index = _app_state.get_index()

        inheritance_map: Dict[str, List[str]] = {}
        all_classes = list(index.classes.keys())

        for cls_name, cls in index.classes.items():
            for base in cls.bases:
                if base not in inheritance_map:
                    inheritance_map[base] = []
                inheritance_map[base].append(cls_name)

        # Find root classes
        roots = []
        for cls_name, cls in index.classes.items():
            if not cls.bases or all(b not in index.classes for b in cls.bases):
                roots.append(cls_name)

        def _build_tree(name: str) -> Dict[str, Any]:
            children = inheritance_map.get(name, [])
            cls = index.classes.get(name)
            return {
                "name": name,
                "summary": cls.docstring.summary if cls and cls.docstring else None,
                "children": [_build_tree(child) for child in children],
            }

        tree = [_build_tree(root) for root in sorted(roots)]

        return {
            "project": index.project_name,
            "version": index.version,
            "hierarchy": {
                "roots": tree,
                "all_classes": sorted(all_classes),
                "inheritance_map": {
                    k: sorted(v) for k, v in sorted(inheritance_map.items())
                },
            },
        }

    # ── Statistics ──

    @app.get("/api/stats", tags=["Statistics"])
    async def get_stats():
        """Get documentation statistics.

        Returns counts of modules, classes, functions, and other
        documentation metrics.
        """
        index = _app_state.get_index()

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
            "project": index.project_name,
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

    # ── Full index ──

    @app.get("/api/index", tags=["Index"])
    async def get_full_index():
        """Get the complete documentation index as JSON.

        This endpoint returns the entire parsed documentation tree,
        suitable for AI agents that need to analyze the full project.
        """
        index = _app_state.get_index()

        modules_data = {}
        for mod_name, mod in index.modules.items():
            modules_data[mod_name] = _module_to_dict(mod)

        classes_data = {}
        for cls_name, cls in index.classes.items():
            classes_data[cls_name] = _class_to_dict(cls)

        functions_data = {}
        for func_name, func in index.functions.items():
            functions_data[func_name] = _function_to_dict(func)

        return {
            "project_name": index.project_name,
            "version": index.version,
            "modules": modules_data,
            "classes": classes_data,
            "functions": functions_data,
            "source_root": index.source_root,
            "parser_version": index.parser_version,
        }

    # ── Rebuild ──

    @app.post("/api/rebuild", tags=["Management"])
    async def rebuild():
        """Trigger a documentation rebuild.

        Re-parses the source package and refreshes the documentation index.
        This is useful for live-preview workflows where source code changes.
        """
        try:
            index = _reparse(app)
            return {
                "status": "ok",
                "project": index.project_name,
                "modules": len(index.modules),
                "classes": len(index.classes),
                "functions": len(index.functions),
            }
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Rebuild failed: {e}")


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
# Static file serving
# ---------------------------------------------------------------------------


def _mount_static(app: FastAPI) -> None:
    """Mount static asset directories.

    If the HTML output directory exists, serve it at /docs/.
    """
    config: DocumaticConfig = app.state.config
    output_dir = config.output

    if output_dir.is_dir():
        app.mount(
            "/docs",
            StaticFiles(directory=str(output_dir), html=True),
            name="docs-static",
        )