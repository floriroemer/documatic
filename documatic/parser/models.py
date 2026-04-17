"""Pydantic models for Documatic's parsed documentation data.

These models define the structured representation of Python source code
that the parser produces and the generator consumes.  They form the
canonical data contract between the parsing layer and the output layer.

Model hierarchy
---------------
DocumentationIndex
├── PackageInfo
│   └── ModuleInfo (flat lookup by qualified name)
│       ├── ClassInfo
│       │   ├── FunctionInfo  (methods)
│       │   ├── AttributeInfo  (class-level data attributes)
│       │   └── ClassInfo  (nested classes)
│       ├── FunctionInfo  (module-level functions)
│       └── AttributeInfo  (module-level variables)
├── Docstring
│   ├── CrossRef
│   ├── RaisesInfo
│   └── ExampleInfo
└── SourceLocation
"""

from __future__ import annotations

import enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ── Enumerations ────────────────────────────────────────────────────────────


class MemberKind(str, enum.Enum):
    """What kind of AST member this is."""

    MODULE = "module"
    CLASS = "class"
    FUNCTION = "function"
    ATTRIBUTE = "attribute"
    METHOD = "method"


class Visibility(str, enum.Enum):
    """Visibility / access level."""

    PUBLIC = "public"
    PROTECTED = "protected"  # starts with single underscore
    PRIVATE = "private"  # starts with double underscore


class DecoratorKind(str, enum.Enum):
    """Categories of well-known decorators."""

    CLASSMETHOD = "classmethod"
    STATICMETHOD = "staticmethod"
    PROPERTY = "property"
    ABSTRACT = "abstract"
    OVERLOAD = "overload"
    CUSTOM = "custom"


class ParameterKind(str, enum.Enum):
    """Parameter binding kind (mirrors ``inspect.Parameter.kind``)."""

    POSITIONAL_ONLY = "positional_only"
    POSITIONAL_OR_KEYWORD = "positional_or_keyword"
    VAR_POSITIONAL = "var_positional"  # *args
    KEYWORD_ONLY = "keyword_only"
    VAR_KEYWORD = "var_keyword"  # **kwargs


class CrossRefRole(str, enum.Enum):
    """Sphinx-style cross-reference roles found in docstrings."""

    CLASS = "class"
    FUNC = "func"
    METH = "meth"
    ATTR = "attr"
    OBJ = "obj"
    MOD = "mod"
    EXC = "exc"
    DATA = "data"


# ── Small helper models ─────────────────────────────────────────────────────


class SourceLocation(BaseModel):
    """Where in a source file the member is defined."""

    file: str = Field(description="Relative file path from project root")
    line_start: int = Field(description="1-based starting line number")
    line_end: int | None = Field(default=None, description="1-based ending line number (None if unknown)")


class Parameter(BaseModel):
    """A single function/method parameter."""

    name: str = Field(description="Parameter name")
    annotation: str | None = Field(default=None, description="Type annotation as a string, e.g. 'int | None'")
    default: str | None = Field(default=None, description="Default value as a string, e.g. 'None'")
    kind: ParameterKind = Field(
        default=ParameterKind.POSITIONAL_OR_KEYWORD, description="Binding kind"
    )
    description: str | None = Field(default=None, description="Docstring description of this parameter")


class ReturnInfo(BaseModel):
    """Return type and description."""

    annotation: str | None = Field(default=None, description="Return type annotation string")
    description: str | None = Field(default=None, description="Description of the return value")


class DecoratorInfo(BaseModel):
    """A decorator applied to a class or function."""

    name: str = Field(description="Decorator name, e.g. 'property'")
    args: str | None = Field(default=None, description="Decorator call arguments as source text")
    kind: DecoratorKind = Field(default=DecoratorKind.CUSTOM, description="Classification of the decorator")


class CrossRef(BaseModel):
    """A cross-reference extracted from a docstring (e.g. :class:`Foo`)."""

    role: CrossRefRole = Field(description="The Sphinx-style role")
    target: str = Field(description="The dotted name referenced")
    raw_text: str = Field(description="Original text inside backticks")


class RaisesInfo(BaseModel):
    """An exception documented as raised by a function."""

    exception: str = Field(description="Exception class name, e.g. 'ValueError'")
    description: str | None = Field(default=None, description="Condition under which this exception is raised")


class ExampleInfo(BaseModel):
    """A code example extracted from a docstring."""

    title: str | None = Field(default=None, description="Optional title for the example")
    code: str = Field(description="The example code text")
    language: str = Field(default="python", description="Language identifier for syntax highlighting")


class SeeAlsoDoc(BaseModel):
    """A cross-reference to another documented entity."""

    target: str = Field(description="Fully-qualified name of the referenced entity")
    description: str | None = Field(default=None, description="Optional context for the reference")


# ── Docstring model ──────────────────────────────────────────────────────────


class Docstring(BaseModel):
    """Parsed docstring with structured sections.

    This model captures the raw docstring text and its decomposed
    sections (summary, description, params, returns, raises, examples).
    """

    raw: str = Field(description="The original docstring text")
    summary: str | None = Field(default=None, description="First line / short description")
    description: str | None = Field(default=None, description="Extended description (rest of body)")
    params: Dict[str, str] = Field(default_factory=dict, description=":param name: description")
    returns: str | None = Field(default=None, description=":returns: / :return: description")
    return_type: str | None = Field(default=None, description=":rtype: annotation")
    raises: List[RaisesInfo] = Field(default_factory=list, description=":raises: / :raises: entries")
    examples: List[ExampleInfo] = Field(default_factory=list, description="Code examples")
    attributes: Dict[str, str] = Field(default_factory=dict, description=":attr name: description")
    cross_refs: List[CrossRef] = Field(default_factory=list, description="Sphinx-style cross-references")


# ── Core member models ───────────────────────────────────────────────────────


class AttributeInfo(BaseModel):
    """A module-level or class-level attribute/variable."""

    name: str = Field(description="Attribute name")
    annotation: str | None = Field(default=None, description="Type annotation string")
    default: str | None = Field(default=None, description="Default value as source string")
    docstring: Docstring | None = Field(default=None, description="Inline docstring, if any")
    visibility: Visibility = Field(default=Visibility.PUBLIC, description="Visibility level")
    source: SourceLocation | None = Field(default=None, description="Source file location")


class FunctionInfo(BaseModel):
    """A standalone function or method.

    This model is used for both module-level functions and class methods.
    For methods, the ``parent_class`` field links back to the owning class.
    """

    name: str = Field(description="Function/method name")
    qualname: str = Field(description="Fully-qualified dotted name, e.g. 'pkg.module.Class.method'")
    parameters: List[Parameter] = Field(default_factory=list, description="Ordered list of parameters")
    return_info: ReturnInfo | None = Field(default=None, description="Return value documentation")
    decorators: List[DecoratorInfo] = Field(default_factory=list, description="Applied decorators")
    docstring: Docstring | None = Field(default=None, description="Parsed docstring")
    visibility: Visibility = Field(default=Visibility.PUBLIC, description="Visibility level")
    is_async: bool = Field(default=False, description="Whether this is an async function/method")
    is_generator: bool = Field(default=False, description="Whether this is a generator function")
    is_abstract: bool = Field(default=False, description="Whether this is an abstract method")
    source: SourceLocation | None = Field(default=None, description="Source file location")
    source_code: str | None = Field(default=None, description="Raw source text of the function")
    parent_class: str | None = Field(default=None, description="Qualified name of the owning class (for methods)")
    see_also: List[SeeAlsoDoc] = Field(default_factory=list, description="Cross-references")
    overrides: str | None = Field(default=None, description="Qualified name of the overridden method, if any")


class ClassInfo(BaseModel):
    """A class definition.

    Contains methods, attributes, nested classes, and inheritance info.
    """

    name: str = Field(description="Class name")
    qualname: str = Field(description="Fully-qualified dotted name")
    bases: List[str] = Field(default_factory=list, description="Base class qualified names")
    docstring: Docstring | None = Field(default=None, description="Parsed class docstring")
    methods: List[FunctionInfo] = Field(default_factory=list, description="Methods defined in this class")
    attributes: List[AttributeInfo] = Field(default_factory=list, description="Class-level data attributes")
    nested_classes: List[ClassInfo] = Field(default_factory=list, description="Classes nested inside this class")
    decorators: List[DecoratorInfo] = Field(default_factory=list, description="Class decorators")
    visibility: Visibility = Field(default=Visibility.PUBLIC, description="Visibility level")
    is_abstract: bool = Field(default=False, description="Whether this is an abstract class")
    source: SourceLocation | None = Field(default=None, description="Source file location")
    source_code: str | None = Field(default=None, description="Full class source text")
    inherited_members: List[str] = Field(
        default_factory=list,
        description="Fully-qualified names of inherited members (resolved at index time)",
    )
    see_also: List[SeeAlsoDoc] = Field(default_factory=list, description="Cross-references")


class ModuleInfo(BaseModel):
    """A single Python module (.py file)."""

    name: str = Field(description="Dotted module name, e.g. 'pkg.sub.mod'")
    file: str = Field(description="Path to the .py file")
    docstring: Docstring | None = Field(default=None, description="Parsed module docstring")
    functions: List[FunctionInfo] = Field(default_factory=list, description="Top-level functions")
    classes: List[ClassInfo] = Field(default_factory=list, description="Top-level classes")
    attributes: List[AttributeInfo] = Field(default_factory=list, description="Module-level variables")
    source: SourceLocation | None = Field(default=None, description="Source file location")
    is_package: bool = Field(default=False, description="True if this is __init__.py")
    submodules: List[str] = Field(default_factory=list, description="Qualified names of child modules")


class PackageInfo(BaseModel):
    """A Python package (directory with __init__.py)."""

    name: str = Field(description="Package name")
    root_module: ModuleInfo | None = Field(default=None, description="The __init__.py module")
    submodules: List[ModuleInfo] = Field(default_factory=list, description="All modules in the package")
    sub_packages: List[PackageInfo] = Field(default_factory=list, description="Nested sub-packages")


# ── Top-level index ──────────────────────────────────────────────────────────


class DocumentationIndex(BaseModel):
    """Root model representing the full parsed documentation tree.

    This is the single object that the parser emits and the generator
    consumes.  It contains every module, class, function, and attribute
    discovered during parsing, along with package-level metadata.

    The ``modules`` dict provides fast lookup by qualified name, while
    ``root_package`` preserves the hierarchical tree structure.
    """

    project_name: str = Field(description="Package name")
    version: str | None = Field(default=None, description="Package version string")
    root_package: PackageInfo | None = Field(default=None, description="Hierarchical package tree")

    # ── Flat lookup tables for fast access ──
    modules: Dict[str, ModuleInfo] = Field(
        default_factory=dict, description="Mapping of qualified module name → ModuleInfo"
    )
    classes: Dict[str, ClassInfo] = Field(
        default_factory=dict, description="Mapping of qualified class name → ClassInfo"
    )
    functions: Dict[str, FunctionInfo] = Field(
        default_factory=dict, description="Mapping of qualified function name → FunctionInfo"
    )

    # ── Cross-references ──
    cross_refs: List[CrossRef] = Field(
        default_factory=list, description="All cross-references collected across the project"
    )

    # ── Metadata ──
    source_root: str | None = Field(default=None, description="Project root path used for parsing")
    parser_version: str = Field(default="0.1.0", description="Parser version that produced this index")

    # ── Lookup helpers ──

    def all_classes(self) -> List[ClassInfo]:
        """Flatten all classes across all modules."""
        return [cls for mod in self.modules.values() for cls in mod.classes]

    def all_functions(self) -> List[FunctionInfo]:
        """Flatten all top-level functions across all modules."""
        return [fn for mod in self.modules.values() for fn in mod.functions]

    def get_module(self, qualified_name: str) -> ModuleInfo | None:
        """Look up a module by its qualified name."""
        return self.modules.get(qualified_name)

    def get_class(self, qualified_name: str) -> ClassInfo | None:
        """Look up a class by its qualified name."""
        return self.classes.get(qualified_name)

    def get_function(self, qualified_name: str) -> FunctionInfo | None:
        """Look up a function by its qualified name."""
        return self.functions.get(qualified_name)

    def search(self, query: str) -> List[FunctionInfo | ClassInfo]:
        """Simple name-based search across all documented entities."""
        results: List[FunctionInfo | ClassInfo] = []
        q = query.lower()
        for cls in self.classes.values():
            if q in cls.name.lower() or q in cls.qualname.lower():
                results.append(cls)
        for fn in self.functions.values():
            if q in fn.name.lower() or q in fn.qualname.lower():
                results.append(fn)
        return results