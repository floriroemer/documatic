"""Tests for the Pydantic documentation models."""

from documatic.parser.models import (
    AttributeInfo,
    ClassInfo,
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
    SourceLocation,
    Visibility,
)


class TestSourceLocation:
    def test_basic(self):
        loc = SourceLocation(file="src/mod.py", line_start=10, line_end=20)
        assert loc.file == "src/mod.py"
        assert loc.line_start == 10
        assert loc.line_end == 20

    def test_optional_end(self):
        loc = SourceLocation(file="src/mod.py", line_start=10)
        assert loc.line_end is None


class TestParameter:
    def test_basic(self):
        p = Parameter(name="x", annotation="int", default="0")
        assert p.name == "x"
        assert p.annotation == "int"
        assert p.default == "0"

    def test_defaults(self):
        p = Parameter(name="y")
        assert p.annotation is None
        assert p.default is None
        assert p.kind == ParameterKind.POSITIONAL_OR_KEYWORD


class TestFunctionInfo:
    def test_basic(self):
        fn = FunctionInfo(name="hello", qualname="pkg.mod.hello")
        assert fn.name == "hello"
        assert fn.qualname == "pkg.mod.hello"
        assert fn.visibility == Visibility.PUBLIC
        assert fn.is_async is False

    def test_with_params(self):
        fn = FunctionInfo(
            name="greet",
            qualname="pkg.mod.greet",
            parameters=[
                Parameter(name="name", annotation="str"),
                Parameter(name="loud", kind=ParameterKind.KEYWORD_ONLY, default="False"),
            ],
            return_info=ReturnInfo(annotation="str", description="A greeting"),
        )
        assert len(fn.parameters) == 2
        assert fn.parameters[0].name == "name"
        assert fn.return_info.description == "A greeting"


class TestClassInfo:
    def test_basic(self):
        cls = ClassInfo(name="Foo", qualname="pkg.mod.Foo", bases=["object"])
        assert cls.name == "Foo"
        assert cls.bases == ["object"]
        assert cls.methods == []
        assert cls.is_abstract is False

    def test_with_methods(self):
        method = FunctionInfo(name="__init__", qualname="pkg.mod.Foo.__init__")
        cls = ClassInfo(
            name="Foo",
            qualname="pkg.mod.Foo",
            methods=[method],
        )
        assert len(cls.methods) == 1
        assert cls.methods[0].name == "__init__"


class TestModuleInfo:
    def test_basic(self):
        mod = ModuleInfo(name="pkg.mod", file="pkg/mod.py")
        assert mod.name == "pkg.mod"
        assert mod.is_package is False

    def test_package(self):
        mod = ModuleInfo(name="pkg", file="pkg/__init__.py", is_package=True)
        assert mod.is_package is True


class TestDocumentationIndex:
    def test_empty_index(self):
        index = DocumentationIndex(project_name="test_pkg")
        assert index.project_name == "test_pkg"
        assert len(index.modules) == 0

    def test_search(self):
        fn = FunctionInfo(name="hello", qualname="pkg.mod.hello")
        cls = ClassInfo(name="World", qualname="pkg.mod.World")
        mod = ModuleInfo(
            name="pkg.mod",
            file="pkg/mod.py",
            functions=[fn],
            classes=[cls],
        )
        index = DocumentationIndex(
            project_name="test_pkg",
            modules={"pkg.mod": mod},
            classes={"pkg.mod.World": cls},
            functions={"pkg.mod.hello": fn},
        )
        results = index.search("hello")
        assert len(results) == 1
        assert results[0].name == "hello"

        results = index.search("World")
        assert len(results) == 1
        assert results[0].name == "World"

    def test_all_classes(self):
        cls = ClassInfo(name="Foo", qualname="pkg.mod.Foo")
        mod = ModuleInfo(name="pkg.mod", file="pkg/mod.py", classes=[cls])
        index = DocumentationIndex(
            project_name="test_pkg",
            modules={"pkg.mod": mod},
        )
        all_cls = index.all_classes()
        assert len(all_cls) == 1
        assert all_cls[0].name == "Foo"

    def test_json_round_trip(self):
        """Test that models can be serialized to JSON and back."""
        fn = FunctionInfo(
            name="add",
            qualname="pkg.mod.add",
            parameters=[
                Parameter(name="a", annotation="int"),
                Parameter(name="b", annotation="int"),
            ],
            return_info=ReturnInfo(annotation="int"),
        )
        index = DocumentationIndex(
            project_name="test_pkg",
            version="1.0.0",
            modules={},
            functions={"pkg.mod.add": fn},
        )
        # Serialize
        json_str = index.model_dump_json()
        # Deserialize
        restored = DocumentationIndex.model_validate_json(json_str)
        assert restored.project_name == "test_pkg"
        assert restored.functions["pkg.mod.add"].name == "add"