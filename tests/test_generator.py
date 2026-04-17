"""Tests for the API generator, HTML generator, and FastAPI app."""

import json
import tempfile
from pathlib import Path

import pytest

from documatic.parser.models import (
    AttributeInfo,
    ClassInfo,
    DecoratorInfo,
    Docstring,
    DocumentationIndex,
    FunctionInfo,
    ModuleInfo,
    Parameter,
    ParameterKind,
    ReturnInfo,
    SourceLocation,
    Visibility,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_docstring():
    """A sample docstring with all fields."""
    return Docstring(
        raw="Calculate the sum of two numbers.\n\nThis function adds a and b together.\n\nParameters\n----------\na : int\n    The first number.\nb : int\n    The second number.\n\nReturns\n-------\nint\n    The sum of a and b.\n\nRaises\n------\nValueError\n    If a or b is negative.\n\nExamples\n--------\n>>> add(1, 2)\n3",
        summary="Calculate the sum of two numbers.",
        description="This function adds a and b together.",
        params={"a": "The first number.", "b": "The second number."},
        returns="The sum of a and b.",
        return_type="int",
        raises=[{"exception": "ValueError", "description": "If a or b is negative."}],
        examples=[{"title": None, "code": ">>> add(1, 2)\n3", "language": "python"}],
        attributes={},
        cross_refs=[],
    )


@pytest.fixture
def sample_function(sample_docstring):
    """A sample FunctionInfo."""
    return FunctionInfo(
        name="add",
        qualname="mypackage.utils.add",
        parameters=[
            Parameter(name="a", annotation="int", description="The first number.", kind=ParameterKind.POSITIONAL_OR_KEYWORD),
            Parameter(name="b", annotation="int", description="The second number.", kind=ParameterKind.POSITIONAL_OR_KEYWORD),
        ],
        return_info=ReturnInfo(annotation="int", description="The sum of a and b."),
        docstring=sample_docstring,
        visibility=Visibility.PUBLIC,
        is_async=False,
        is_generator=False,
        parent_class=None,
        source=SourceLocation(file="mypackage/utils.py", line_start=10, line_end=15),
    )


@pytest.fixture
def sample_class():
    """A sample ClassInfo."""
    return ClassInfo(
        name="Calculator",
        qualname="mypackage.utils.Calculator",
        bases=["object"],
        docstring=Docstring(raw="A simple calculator.", summary="A simple calculator.", description=None, attributes={}),
        methods=[
            FunctionInfo(
                name="add",
                qualname="mypackage.utils.Calculator.add",
                parameters=[
                    Parameter(name="self", kind=ParameterKind.POSITIONAL_OR_KEYWORD),
                    Parameter(name="x", annotation="int", kind=ParameterKind.POSITIONAL_OR_KEYWORD),
                    Parameter(name="y", annotation="int", kind=ParameterKind.POSITIONAL_OR_KEYWORD),
                ],
                return_info=ReturnInfo(annotation="int"),
                docstring=Docstring(raw="Add two numbers.", summary="Add two numbers.", attributes={}),
                visibility=Visibility.PUBLIC,
                is_async=False,
                is_generator=False,
                parent_class="mypackage.utils.Calculator",
            ),
        ],
        attributes=[
            AttributeInfo(name="precision", annotation="int", default="2", visibility=Visibility.PUBLIC),
        ],
        nested_classes=[],
        decorators=[],
        visibility=Visibility.PUBLIC,
        is_abstract=False,
        inherited_members=[],
        source=SourceLocation(file="mypackage/utils.py", line_start=20, line_end=50),
    )


@pytest.fixture
def sample_module(sample_function, sample_class):
    """A sample ModuleInfo."""
    return ModuleInfo(
        name="mypackage.utils",
        file="mypackage/utils.py",
        docstring=Docstring(raw="Utility functions.", summary="Utility functions.", attributes={}),
        functions=[sample_function],
        classes=[sample_class],
        attributes=[
            AttributeInfo(name="VERSION", annotation="str", default="'1.0'", visibility=Visibility.PUBLIC),
        ],
        source=SourceLocation(file="mypackage/utils.py", line_start=1, line_end=100),
        is_package=False,
        submodules=[],
    )


@pytest.fixture
def sample_index(sample_module):
    """A sample DocumentationIndex."""
    index = DocumentationIndex(
        project_name="mypackage",
        version="1.0.0",
        modules={"mypackage.utils": sample_module},
        source_root="/tmp/mypackage",
    )
    # Populate flat lookup tables
    for cls in sample_module.classes:
        index.classes[cls.qualname] = cls
        for method in cls.methods:
            index.functions[method.qualname] = method
    for fn in sample_module.functions:
        index.functions[fn.qualname] = fn
    return index


# ---------------------------------------------------------------------------
# API Generator tests
# ---------------------------------------------------------------------------


class TestAPIGenerator:
    """Tests for the APIGenerator class."""

    def test_generate_creates_output_directory(self, sample_index):
        """Test that generate() creates the expected directory structure."""
        from documatic.generator.api_generator import APIGenerator

        with tempfile.TemporaryDirectory() as tmpdir:
            gen = APIGenerator(sample_index, tmpdir)
            output = gen.generate()

            assert (Path(output) / "docs_server.py").exists()
            assert (Path(output) / "data" / "documentation.json").exists()
            assert (Path(output) / "data" / "search_index.json").exists()
            assert (Path(output) / "data" / "hierarchy.json").exists()
            assert (Path(output) / "data" / "stats.json").exists()
            assert (Path(output) / "requirements.txt").exists()
            assert (Path(output) / "README.md").exists()

    def test_documentation_json_content(self, sample_index):
        """Test that documentation.json contains proper data."""
        from documatic.generator.api_generator import APIGenerator

        with tempfile.TemporaryDirectory() as tmpdir:
            gen = APIGenerator(sample_index, tmpdir)
            gen.generate()

            with open(Path(tmpdir) / "data" / "documentation.json", "r") as f:
                data = json.load(f)

            assert data["project_name"] == "mypackage"
            assert data["version"] == "1.0.0"
            assert "mypackage.utils" in data["modules"]
            assert "mypackage.utils.Calculator" in data["classes"]
            assert "mypackage.utils.add" in data["functions"]

    def test_search_index_content(self, sample_index):
        """Test that search_index.json contains searchable entries."""
        from documatic.generator.api_generator import APIGenerator

        with tempfile.TemporaryDirectory() as tmpdir:
            gen = APIGenerator(sample_index, tmpdir)
            gen.generate()

            with open(Path(tmpdir) / "data" / "search_index.json", "r") as f:
                search_data = json.load(f)

            # Should have entries for modules, classes, and functions
            kinds = {entry["kind"] for entry in search_data}
            assert "module" in kinds
            assert "class" in kinds
            assert "function" in kinds

            # Each entry should have required fields
            for entry in search_data:
                assert "kind" in entry
                assert "name" in entry
                assert "keywords" in entry

    def test_hierarchy_content(self, sample_index):
        """Test that hierarchy.json contains class inheritance data."""
        from documatic.generator.api_generator import APIGenerator

        with tempfile.TemporaryDirectory() as tmpdir:
            gen = APIGenerator(sample_index, tmpdir)
            gen.generate()

            with open(Path(tmpdir) / "data" / "hierarchy.json", "r") as f:
                hierarchy = json.load(f)

            assert "roots" in hierarchy
            assert "all_classes" in hierarchy
            assert "mypackage.utils.Calculator" in hierarchy["all_classes"]

    def test_stats_content(self, sample_index):
        """Test that stats.json contains correct counts."""
        from documatic.generator.api_generator import APIGenerator

        with tempfile.TemporaryDirectory() as tmpdir:
            gen = APIGenerator(sample_index, tmpdir)
            gen.generate()

            with open(Path(tmpdir) / "data" / "stats.json", "r") as f:
                stats = json.load(f)

            assert stats["project_name"] == "mypackage"
            assert stats["module_count"] == 1
            assert stats["class_count"] == 1
            assert stats["function_count"] >= 2  # add + Calculator.add

    def test_server_template_rendering(self, sample_index):
        """Test that the FastAPI server template renders correctly."""
        from documatic.generator.api_generator import APIGenerator

        with tempfile.TemporaryDirectory() as tmpdir:
            gen = APIGenerator(sample_index, tmpdir)
            gen.generate()

            server_content = (Path(tmpdir) / "docs_server.py").read_text()
            assert "FastAPI" in server_content
            assert "mypackage" in server_content


# ---------------------------------------------------------------------------
# HTML Generator tests
# ---------------------------------------------------------------------------


class TestHTMLGenerator:
    """Tests for the HTML generator."""

    def test_generate_html_creates_files(self, sample_index):
        """Test that generate_html creates expected HTML files."""
        from documatic.generator.html import generate_html
        from documatic.utils.config import DocumaticConfig

        with tempfile.TemporaryDirectory() as tmpdir:
            config = DocumaticConfig(
                source_path=".",
                output_path=tmpdir,
                project_name="mypackage",
                project_version="1.0.0",
            )
            output = generate_html(sample_index, config)

            # Check that output directory was created
            output_path = Path(output)
            assert output_path.exists()

            # Check index page
            assert (output_path / "index.html").exists()

            # Check search page
            assert (output_path / "search.html").exists()

            # Check module pages
            modules_dir = output_path / "modules"
            assert modules_dir.exists()

            # Check class pages
            classes_dir = output_path / "classes"
            assert classes_dir.exists()

            # Check function pages
            functions_dir = output_path / "functions"
            assert functions_dir.exists()

    def test_index_html_content(self, sample_index):
        """Test that index.html contains project name and module info."""
        from documatic.generator.html import generate_html
        from documatic.utils.config import DocumaticConfig

        with tempfile.TemporaryDirectory() as tmpdir:
            config = DocumaticConfig(
                source_path=".",
                output_path=tmpdir,
                project_name="mypackage",
                project_version="1.0.0",
            )
            output = generate_html(sample_index, config)

            index_content = (Path(output) / "index.html").read_text()
            assert "mypackage" in index_content
            assert "module" in index_content.lower() or "Module" in index_content

    def test_module_html_content(self, sample_index):
        """Test that module pages contain module information."""
        from documatic.generator.html import generate_html
        from documatic.utils.config import DocumaticConfig

        with tempfile.TemporaryDirectory() as tmpdir:
            config = DocumaticConfig(
                source_path=".",
                output_path=tmpdir,
                project_name="mypackage",
                project_version="1.0.0",
            )
            output = generate_html(sample_index, config)

            # Find the module HTML file
            modules_dir = Path(output) / "modules"
            module_files = list(modules_dir.rglob("*.html"))
            assert len(module_files) > 0

            # Read one module page
            module_content = module_files[0].read_text()
            assert "mypackage.utils" in module_content or "utils" in module_content

    def test_search_html_has_data(self, sample_index):
        """Test that search.html contains embedded search data."""
        from documatic.generator.html import generate_html
        from documatic.utils.config import DocumaticConfig

        with tempfile.TemporaryDirectory() as tmpdir:
            config = DocumaticConfig(
                source_path=".",
                output_path=tmpdir,
                project_name="mypackage",
                project_version="1.0.0",
            )
            output = generate_html(sample_index, config)

            search_content = (Path(output) / "search.html").read_text()
            # Should contain JSON search data embedded in the page
            assert "searchData" in search_content or "search_data_json" in search_content

    def test_static_assets_created(self, sample_index):
        """Test that static assets directory is created."""
        from documatic.generator.html import generate_html
        from documatic.utils.config import DocumaticConfig

        with tempfile.TemporaryDirectory() as tmpdir:
            config = DocumaticConfig(
                source_path=".",
                output_path=tmpdir,
                project_name="mypackage",
                project_version="1.0.0",
            )
            output = generate_html(sample_index, config)

            static_dir = Path(output) / "static"
            assert static_dir.exists()
            assert (static_dir / "search_index.json").exists()
            assert (static_dir / "favicon.svg").exists()


# ---------------------------------------------------------------------------
# FastAPI app tests
# ---------------------------------------------------------------------------


class TestFastAPIApp:
    """Tests for the FastAPI application."""

    def test_create_app(self):
        """Test that create_app returns a FastAPI instance."""
        from documatic.api.app import create_app

        app = create_app()
        assert app is not None
        assert app.title == "Documatic"

    def test_create_app_with_config(self):
        """Test that create_app accepts a config."""
        from documatic.api.app import create_app
        from documatic.utils.config import DocumaticConfig

        config = DocumaticConfig(source_path=".", project_name="testproject")
        app = create_app(config)
        assert app is not None

    def test_app_routes_registered(self):
        """Test that all API routes are registered."""
        from documatic.api.app import create_app

        app = create_app()
        routes = [route.path for route in app.routes if hasattr(route, "path")]

        assert "/api/modules" in routes
        assert "/api/classes" in routes
        assert "/api/functions" in routes
        assert "/api/search" in routes
        assert "/api/hierarchy" in routes
        assert "/api/stats" in routes
        assert "/api/rebuild" in routes
        assert "/api/index" in routes


# ---------------------------------------------------------------------------
# Data extraction helper tests
# ---------------------------------------------------------------------------


class TestDataExtraction:
    """Tests for data extraction helpers used by both generators."""

    def test_docstring_to_dict(self, sample_docstring):
        """Test Docstring model conversion."""
        from documatic.generator.api_generator import _docstring_to_dict

        result = _docstring_to_dict(sample_docstring)
        assert result is not None
        assert result["raw"] == sample_docstring.raw
        assert result["summary"] == "Calculate the sum of two numbers."
        assert result["description"] == "This function adds a and b together."
        assert len(result["raises"]) == 1
        assert result["raises"][0]["exception"] == "ValueError"
        assert len(result["examples"]) == 1

    def test_docstring_to_dict_none(self):
        """Test that None docstring returns None."""
        from documatic.generator.api_generator import _docstring_to_dict

        assert _docstring_to_dict(None) is None

    def test_function_to_dict(self, sample_function):
        """Test FunctionInfo model conversion."""
        from documatic.generator.api_generator import _function_to_dict

        result = _function_to_dict(sample_function)
        assert result["name"] == "add"
        assert result["qualname"] == "mypackage.utils.add"
        assert len(result["parameters"]) == 2
        assert result["parameters"][0]["name"] == "a"
        assert result["parameters"][0]["annotation"] == "int"
        assert result["is_async"] is False
        assert result["visibility"] == "public"

    def test_class_to_dict(self, sample_class):
        """Test ClassInfo model conversion."""
        from documatic.generator.api_generator import _class_to_dict

        result = _class_to_dict(sample_class)
        assert result["name"] == "Calculator"
        assert result["qualname"] == "mypackage.utils.Calculator"
        assert result["bases"] == ["object"]
        assert len(result["methods"]) == 1
        assert len(result["attributes"]) == 1
        assert result["is_abstract"] is False

    def test_module_to_dict(self, sample_module):
        """Test ModuleInfo model conversion."""
        from documatic.generator.api_generator import _module_to_dict

        result = _module_to_dict(sample_module)
        assert result["name"] == "mypackage.utils"
        assert result["file"] == "mypackage/utils.py"
        assert len(result["functions"]) == 1
        assert len(result["classes"]) == 1
        assert len(result["attributes"]) == 1

    def test_parameter_to_dict(self):
        """Test Parameter model conversion."""
        from documatic.generator.api_generator import _parameter_to_dict

        param = Parameter(name="x", annotation="int", default="None", kind=ParameterKind.POSITIONAL_OR_KEYWORD)
        result = _parameter_to_dict(param)
        assert result["name"] == "x"
        assert result["annotation"] == "int"
        assert result["default"] == "None"
        assert result["kind"] == "positional_or_keyword"

    def test_source_to_dict(self):
        """Test SourceLocation model conversion."""
        from documatic.generator.api_generator import _source_to_dict

        source = SourceLocation(file="test.py", line_start=10, line_end=20)
        result = _source_to_dict(source)
        assert result["file"] == "test.py"
        assert result["line_start"] == 10
        assert result["line_end"] == 20

    def test_source_to_dict_none(self):
        """Test that None source returns None."""
        from documatic.generator.api_generator import _source_to_dict

        assert _source_to_dict(None) is None

    def test_decorator_to_dict(self):
        """Test DecoratorInfo model conversion."""
        from documatic.generator.api_generator import _decorator_to_dict

        dec = DecoratorInfo(name="property", kind="property")
        result = _decorator_to_dict(dec)
        assert result["name"] == "property"
        assert result["kind"] == "property"

    def test_attribute_to_dict(self):
        """Test AttributeInfo model conversion."""
        from documatic.generator.api_generator import _attribute_to_dict

        attr = AttributeInfo(name="count", annotation="int", default="0", visibility=Visibility.PUBLIC)
        result = _attribute_to_dict(attr)
        assert result["name"] == "count"
        assert result["annotation"] == "int"
        assert result["default"] == "0"
        assert result["visibility"] == "public"

    def test_return_info_to_dict(self):
        """Test ReturnInfo model conversion."""
        from documatic.generator.api_generator import _return_info_to_dict

        ret = ReturnInfo(annotation="int", description="The result.")
        result = _return_info_to_dict(ret)
        assert result["annotation"] == "int"
        assert result["description"] == "The result."

    def test_return_info_to_dict_none(self):
        """Test that None ReturnInfo returns None."""
        from documatic.generator.api_generator import _return_info_to_dict

        assert _return_info_to_dict(None) is None


# ---------------------------------------------------------------------------
# Search index builder tests
# ---------------------------------------------------------------------------


class TestSearchIndexBuilder:
    """Tests for the search index builder."""

    def test_search_index_has_all_kinds(self, sample_index):
        """Test that search index includes modules, classes, and functions."""
        from documatic.generator.api_generator import _build_search_index

        search_data = _build_search_index(sample_index)
        kinds = {entry["kind"] for entry in search_data}
        assert "module" in kinds
        assert "class" in kinds
        assert "function" in kinds

    def test_search_index_entry_fields(self, sample_index):
        """Test that each search index entry has required fields."""
        from documatic.generator.api_generator import _build_search_index

        search_data = _build_search_index(sample_index)
        for entry in search_data:
            assert "kind" in entry
            assert "name" in entry
            assert "keywords" in entry
            assert entry["kind"] in ("module", "class", "function", "method")

    def test_search_index_method_kind(self, sample_index):
        """Test that methods are correctly identified."""
        from documatic.generator.api_generator import _build_search_index

        search_data = _build_search_index(sample_index)
        methods = [e for e in search_data if e["kind"] == "method"]
        assert len(methods) >= 1
        # Calculator.add should be a method
        method_names = [m["name"] for m in methods]
        assert "mypackage.utils.Calculator.add" in method_names


# ---------------------------------------------------------------------------
# Hierarchy builder tests
# ---------------------------------------------------------------------------


class TestHierarchyBuilder:
    """Tests for the hierarchy builder."""

    def test_hierarchy_structure(self, sample_index):
        """Test that hierarchy has expected structure."""
        from documatic.generator.api_generator import _build_hierarchy

        hierarchy = _build_hierarchy(sample_index)
        assert "roots" in hierarchy
        assert "all_classes" in hierarchy
        assert "inheritance_map" in hierarchy

    def test_hierarchy_contains_classes(self, sample_index):
        """Test that hierarchy contains known classes."""
        from documatic.generator.api_generator import _build_hierarchy

        hierarchy = _build_hierarchy(sample_index)
        assert "mypackage.utils.Calculator" in hierarchy["all_classes"]


# ---------------------------------------------------------------------------
# Stats builder tests
# ---------------------------------------------------------------------------


class TestStatsBuilder:
    """Tests for the stats builder."""

    def test_stats_counts(self, sample_index):
        """Test that stats contains correct counts."""
        from documatic.generator.api_generator import _build_stats

        stats = _build_stats(sample_index)
        assert stats["project_name"] == "mypackage"
        assert stats["module_count"] == 1
        assert stats["class_count"] == 1
        assert stats["function_count"] >= 2

    def test_stats_docstring_count(self, sample_index):
        """Test that total_docstrings is counted correctly."""
        from documatic.generator.api_generator import _build_stats

        stats = _build_stats(sample_index)
        assert stats["total_docstrings"] >= 1