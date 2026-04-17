"""
Documatic parser package.

Provides Python source parsing and runtime inspection capabilities.
"""

from documatic.parser.models import (
    AttributeInfo,
    ClassInfo,
    CrossRef,
    CrossRefRole,
    DecoratorInfo,
    DecoratorKind,
    Docstring,
    DocumentationIndex,
    ExampleInfo,
    FunctionInfo,
    MemberKind,
    ModuleInfo,
    PackageInfo,
    Parameter,
    ParameterKind,
    RaisesInfo,
    ReturnInfo,
    SeeAlsoDoc,
    SourceLocation,
    Visibility,
)

# Core parser functions — available from engine.py
from documatic.parser.engine import parse_package

# PythonParser and parse_module — may be in python_parser or engine
try:
    from documatic.parser.python_parser import PythonParser, parse_module
except ImportError:
    # python_parser may have been merged into engine
    try:
        from documatic.parser.engine import PythonParser, parse_module
    except ImportError:
        PythonParser = None
        parse_module = None

# Runtime inspector is optional — it may not be fully implemented yet
try:
    from documatic.parser.inspector import RuntimeInspector, enrich_index, inspect_class, resolve_mro
except ImportError:
    RuntimeInspector = None
    enrich_index = None
    inspect_class = None
    resolve_mro = None

__all__ = [
    # Models
    "AttributeInfo",
    "ClassInfo",
    "CrossRef",
    "CrossRefRole",
    "DecoratorInfo",
    "DecoratorKind",
    "Docstring",
    "DocumentationIndex",
    "ExampleInfo",
    "FunctionInfo",
    "MemberKind",
    "ModuleInfo",
    "PackageInfo",
    "Parameter",
    "ParameterKind",
    "RaisesInfo",
    "ReturnInfo",
    "SeeAlsoDoc",
    "SourceLocation",
    "Visibility",
    # Parser
    "PythonParser",
    "parse_package",
    "parse_module",
    # Inspector
    "RuntimeInspector",
    "enrich_index",
    "inspect_class",
    "resolve_mro",
]