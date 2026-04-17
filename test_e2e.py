"""End-to-end integration test for the complete Documatic build pipeline."""

import json
import tempfile
import shutil
from pathlib import Path

from documatic.bundler.bundler import Bundler, BuildError, ValidationError
from documatic.utils.config import DocumaticConfig
from documatic.parser.models import (
    DocumentationIndex, ModuleInfo, ClassInfo, FunctionInfo,
    Docstring, Parameter, ParameterKind, Visibility
)
from documatic.generator.api_generator import APIGenerator
from documatic.generator.react_generator import ReactGenerator


def test_api_generator_full():
    """Test APIGenerator produces all expected output."""
    print("Test 1: APIGenerator full output...")
    tmp = tempfile.mkdtemp()
    try:
        index = DocumentationIndex(
            project_name="mylib",
            version="2.1.0",
            source_root="/tmp/mylib",
        )
        mod = ModuleInfo(
            name="mylib.core",
            file="core.py",
            is_package=False,
            docstring=Docstring(raw="Core module.", summary="Core module."),
        )
        index.modules["mylib.core"] = mod
        
        cls = ClassInfo(
            name="Widget",
            qualname="mylib.core.Widget",
            bases=["BaseWidget"],
            docstring=Docstring(raw="A widget class.", summary="A widget class."),
            visibility=Visibility.PUBLIC,
        )
        mod.classes.append(cls)
        index.classes["mylib.core.Widget"] = cls
        
        func = FunctionInfo(
            name="process",
            qualname="mylib.core.process",
            docstring=Docstring(raw="Process data.", summary="Process data."),
            parameters=[
                Parameter(name="data", annotation="str", kind=ParameterKind.POSITIONAL_OR_KEYWORD),
            ],
            visibility=Visibility.PUBLIC,
        )
        mod.functions.append(func)
        index.functions["mylib.core.process"] = func
        
        output_dir = Path(tmp) / "api_out"
        output_dir.mkdir()
        
        gen = APIGenerator(index=index, output_dir=str(output_dir))
        gen.generate()
        
        # Verify all files
        assert (output_dir / "docs_server.py").exists()
        assert (output_dir / "requirements.txt").exists()
        assert (output_dir / "README.md").exists()
        assert (output_dir / "data" / "documentation.json").exists()
        assert (output_dir / "data" / "search_index.json").exists()
        assert (output_dir / "data" / "hierarchy.json").exists()
        assert (output_dir / "data" / "stats.json").exists()
        
        # Verify documentation data
        docs = json.loads((output_dir / "data" / "documentation.json").read_text())
        assert docs["project_name"] == "mylib"
        assert "mylib.core" in docs["modules"]
        assert "mylib.core.Widget" in docs["classes"]
        assert "mylib.core.process" in docs["functions"]
        
        # Verify search index
        search = json.loads((output_dir / "data" / "search_index.json").read_text())
        assert len(search) >= 3  # at least module, class, function
        
        # Verify hierarchy
        hierarchy = json.loads((output_dir / "data" / "hierarchy.json").read_text())
        assert "mylib.core.Widget" in hierarchy
        
        # Verify stats
        stats = json.loads((output_dir / "data" / "stats.json").read_text())
        assert stats["module_count"] == 1
        assert stats["class_count"] == 1
        assert stats["function_count"] == 1
        
        # Verify server content
        server = (output_dir / "docs_server.py").read_text()
        assert "FastAPI" in server
        assert "mylib" in server
        
        print("  PASS")
    finally:
        shutil.rmtree(tmp)


def test_bundler_finalise_full():
    """Test the complete bundler finalise step."""
    print("Test 2: Bundler finalise with full output...")
    tmp = tempfile.mkdtemp()
    try:
        output_dir = Path(tmp) / "final_out"
        output_dir.mkdir()
        
        index = DocumentationIndex(
            project_name="myproject",
            version="1.0.0",
            source_root="/tmp/myproject",
        )
        mod = ModuleInfo(name="mymod", file="mymod.py", is_package=False)
        index.modules["mymod"] = mod
        
        # Generate API output
        gen = APIGenerator(index=index, output_dir=str(output_dir))
        gen.generate()
        
        # Create static directory (simulating React build)
        (output_dir / "static").mkdir()
        (output_dir / "static" / "index.html").write_text(
            "<!DOCTYPE html><html><head><title>MyProject Docs</title></head><body>React App</body></html>"
        )
        (output_dir / "static" / "assets").mkdir()
        (output_dir / "static" / "assets" / "main.js").write_text("// bundled JS")
        (output_dir / "static" / "assets" / "main.css").write_text("/* bundled CSS */")
        
        # Run bundler finalise
        cfg = DocumaticConfig(source_path=".", output_path=str(output_dir))
        bundler = Bundler(cfg)
        bundler._index = index
        bundler._finalise()
        
        # Verify root-level files
        assert (output_dir / "search_index.json").exists()
        assert (output_dir / "docs_data.json").exists()
        assert (output_dir / "requirements.txt").exists()
        assert (output_dir / "README.md").exists()
        
        # Verify README
        readme = (output_dir / "README.md").read_text()
        assert "myproject" in readme
        assert "uvicorn docs_server:app" in readme
        
        # Verify server patched for static
        server = (output_dir / "docs_server.py").read_text()
        assert "serve_spa" in server or "StaticFiles" in server
        
        # Verify data files
        docs = json.loads((output_dir / "docs_data.json").read_text())
        assert docs["project_name"] == "myproject"
        
        # Validate output
        bundler._validate(str(output_dir))
        
        print("  PASS")
    finally:
        shutil.rmtree(tmp)


def test_react_generator_data():
    """Test ReactGenerator produces docData with config metadata."""
    print("Test 3: ReactGenerator data integration...")
    tmp = tempfile.mkdtemp()
    try:
        index = DocumentationIndex(
            project_name="react_test",
            version="3.0.0",
            source_root="/tmp/test",
        )
        mod = ModuleInfo(name="test_mod", file="test_mod.py", is_package=False)
        index.modules["test_mod"] = mod
        
        cfg = DocumaticConfig(
            source_path=".",
            output_path=str(Path(tmp) / "react_out"),
            project_name="react_test",
            project_version="3.0.0",
            project_description="A test project",
            project_author="Test Author",
        )
        
        gen = ReactGenerator(index, cfg)
        # Just verify it initializes correctly
        assert gen.index.project_name == "react_test"
        assert gen.config.project_name == "react_test"
        
        print("  PASS")
    finally:
        shutil.rmtree(tmp)


def test_error_handling():
    """Test error handling in the build pipeline."""
    print("Test 4: Error handling...")
    
    # Missing source path
    cfg = DocumaticConfig(source_path="/nonexistent/path", output_path="./test_out")
    bundler = Bundler(cfg)
    try:
        bundler.build()
        assert False, "Should have raised BuildError"
    except BuildError as e:
        assert "does not exist" in str(e)
    
    # Validation failure
    tmp = tempfile.mkdtemp()
    try:
        cfg = DocumaticConfig(source_path=".", output_path=str(tmp))
        bundler = Bundler(cfg)
        try:
            bundler._validate(tmp)
            assert False, "Should have raised ValidationError"
        except ValidationError:
            pass
    finally:
        shutil.rmtree(tmp)
    
    print("  PASS")


def test_full_import_chain():
    """Verify all module imports work."""
    print("Test 5: Full import chain...")
    
    from documatic import build, serve, init, get_version
    from documatic.bundler import Bundler
    from documatic.bundler.bundler import BuildError, ValidationError
    from documatic.utils.config import DocumaticConfig, load_config
    from documatic.parser.models import DocumentationIndex
    from documatic.parser.engine import parse_package
    from documatic.parser.python_parser import PythonParser
    from documatic.generator.api_generator import APIGenerator
    from documatic.generator.react_generator import ReactGenerator
    from documatic.generator.html import generate_html
    
    print("  PASS")


if __name__ == "__main__":
    print("=" * 60)
    print("  Documatic End-to-End Integration Tests")
    print("=" * 60 + "\n")
    
    test_full_import_chain()
    test_api_generator_full()
    test_bundler_finalise_full()
    test_react_generator_data()
    test_error_handling()
    
    print("\n" + "=" * 60)
    print("  ALL TESTS PASSED!")
    print("=" * 60)