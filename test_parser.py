#!/usr/bin/env python
"""Integration tests for the python_parser module."""

import tempfile
import os
import shutil

from documatic.parser.python_parser import PythonParser, parse_docstring
from documatic.parser.models import Visibility, ParameterKind, DecoratorKind


def test_docstring_rst():
    ds = parse_docstring(
        'Calculate the sum of two numbers.\n\n'
        ':param a: First number\n'
        ':param b: Second number\n'
        ':returns: The sum of a and b\n'
        ':rtype: int\n'
        ':raises ValueError: If inputs are invalid\n'
    )
    assert ds is not None
    assert ds.summary == 'Calculate the sum of two numbers.'
    assert 'a' in ds.params
    assert 'b' in ds.params
    assert ds.returns == 'The sum of a and b'
    assert ds.return_type == 'int'
    assert len(ds.raises) == 1
    assert ds.raises[0].exception == 'ValueError'
    print("  PASSED: rst docstring test")


def test_docstring_google():
    ds = parse_docstring(
        'Process data from the given source.\n\n'
        'Args:\n'
        '    source: The data source\n'
        '    verbose: Whether to print progress\n\n'
        'Returns:\n'
        '    The processed data\n\n'
        'Raises:\n'
        '    IOError: If the source cannot be read\n'
    )
    assert ds is not None
    assert ds.summary == 'Process data from the given source.'
    assert 'source' in ds.params, f"Expected 'source' in params, got {ds.params}"
    assert 'verbose' in ds.params, f"Expected 'verbose' in params, got {ds.params}"
    assert ds.returns is not None
    print("  PASSED: Google-style docstring test")


def test_docstring_cross_refs():
    ds = parse_docstring('See :class:`MyClass` and :func:`my_func` for details.')
    assert ds is not None
    assert len(ds.cross_refs) == 2
    assert ds.cross_refs[0].role.value == 'class'
    assert ds.cross_refs[0].target == 'MyClass'
    print("  PASSED: cross-reference test")


def test_docstring_empty():
    assert parse_docstring(None) is None
    assert parse_docstring('') is None
    assert parse_docstring('   ') is None
    print("  PASSED: empty docstring test")


def test_visibility():
    from documatic.parser.python_parser import _visibility
    assert _visibility('__init__') == Visibility.PUBLIC
    assert _visibility('__str__') == Visibility.PUBLIC
    assert _visibility('__private') == Visibility.PRIVATE
    assert _visibility('_protected') == Visibility.PROTECTED
    assert _visibility('public') == Visibility.PUBLIC
    print("  PASSED: visibility test")


def test_decorator_kind():
    from documatic.parser.python_parser import _decorator_kind
    assert _decorator_kind('classmethod') == DecoratorKind.CLASSMETHOD
    assert _decorator_kind('staticmethod') == DecoratorKind.STATICMETHOD
    assert _decorator_kind('property') == DecoratorKind.PROPERTY
    assert _decorator_kind('abstractmethod') == DecoratorKind.ABSTRACT
    assert _decorator_kind('abc.abstractmethod') == DecoratorKind.ABSTRACT
    assert _decorator_kind('overload') == DecoratorKind.OVERLOAD
    assert _decorator_kind('my_decorator') == DecoratorKind.CUSTOM
    print("  PASSED: decorator kind test")


def test_parse_package():
    tmpdir = tempfile.mkdtemp()
    try:
        pkg_dir = os.path.join(tmpdir, 'testpkg')
        os.makedirs(pkg_dir)

        with open(os.path.join(pkg_dir, '__init__.py'), 'w') as f:
            f.write('"""Test package."""\n\n__version__ = "1.0.0"\n')

        with open(os.path.join(pkg_dir, 'mymod.py'), 'w') as f:
            f.write('"""A test module."""\n\nfrom typing import Optional\n\nMAX_VALUE: int = 100\n\ndef add(a: int, b: int) -> int:\n    """Add two numbers.\n\n    :param a: First number\n    :param b: Second number\n    :returns: The sum\n    """\n    return a + b\n\nclass Foo:\n    """A test class."""\n\n    def __init__(self, name: str):\n        """Initialize Foo."""\n        self.name = name\n\n    def greet(self) -> str:\n        """Return a greeting."""\n        return f"Hello, {self.name}"\n\n    @property\n    def upper_name(self) -> str:\n        """Return name in uppercase."""\n        return self.name.upper()\n')

        parser = PythonParser(project_name='testpkg', source_root=pkg_dir, include_dunder=True)
        index = parser.parse()

        # Check modules exist
        assert len(index.modules) >= 1, f"Expected at least 1 module, got {list(index.modules.keys())}"

        # Check __init__.py module
        init_mod = index.modules.get('testpkg')
        assert init_mod is not None, f"Expected 'testpkg' module, got {list(index.modules.keys())}"
        assert init_mod.is_package is True

        # Check mymod module
        mymod = index.modules.get('testpkg.mymod')
        assert mymod is not None, f"Expected 'testpkg.mymod' module, got {list(index.modules.keys())}"

        # Check functions
        assert len(mymod.functions) >= 1, f"Expected at least 1 function, got {mymod.functions}"
        add_fn = next((f for f in mymod.functions if f.name == 'add'), None)
        assert add_fn is not None
        assert add_fn.qualname == 'testpkg.mymod.add'
        assert len(add_fn.parameters) == 2
        assert add_fn.return_info is not None
        assert add_fn.return_info.annotation == 'int'

        # Check classes
        assert len(mymod.classes) >= 1
        foo_cls = next((c for c in mymod.classes if c.name == 'Foo'), None)
        assert foo_cls is not None

        # Foo has no explicit bases, so it should have an empty list or ['object']
        # Note: Python AST only captures explicitly listed bases, not implicit object
        print(f"  Foo bases: {foo_cls.bases}")

        # Check methods (including __init__ since include_dunder=True)
        method_names = [m.name for m in foo_cls.methods]
        assert '__init__' in method_names, f"Expected __init__ in methods, got {method_names}"
        assert 'greet' in method_names, f"Expected greet in methods, got {method_names}"

        # Check lookup tables
        assert 'testpkg.mymod.Foo' in index.classes
        assert 'testpkg.mymod.add' in index.functions

        # Check attributes
        assert len(mymod.attributes) >= 1
        max_attr = next((a for a in mymod.attributes if a.name == 'MAX_VALUE'), None)
        assert max_attr is not None
        assert max_attr.annotation == 'int'

        print("  PASSED: full package parse test")
    finally:
        shutil.rmtree(tmpdir)


def test_parse_package_no_dunder():
    tmpdir = tempfile.mkdtemp()
    try:
        pkg_dir = os.path.join(tmpdir, 'testpkg2')
        os.makedirs(pkg_dir)

        with open(os.path.join(pkg_dir, '__init__.py'), 'w') as f:
            f.write('"""Test package."""\n')

        with open(os.path.join(pkg_dir, 'mod.py'), 'w') as f:
            f.write('"""Module."""\n\nclass MyClass:\n    """A class."""\n    def __init__(self):\n        pass\n    def public_method(self):\n        pass\n    def _protected_method(self):\n        pass\n    def __private_method(self):\n        pass\n')

        parser = PythonParser(project_name='testpkg2', source_root=pkg_dir, include_dunder=False, include_private=False)
        index = parser.parse()

        mod = index.modules.get('testpkg2.mod')
        assert mod is not None
        cls = next((c for c in mod.classes if c.name == 'MyClass'), None)
        assert cls is not None

        method_names = [m.name for m in cls.methods]
        assert '__init__' not in method_names, f"__init__ should be excluded, got {method_names}"
        assert '_protected_method' not in method_names, f"_protected_method should be excluded, got {method_names}"
        assert '__private_method' not in method_names, f"__private_method should be excluded, got {method_names}"
        assert 'public_method' in method_names, f"public_method should be included, got {method_names}"

        print("  PASSED: visibility filtering test")
    finally:
        shutil.rmtree(tmpdir)


def test_engine_integration():
    from documatic.parser.engine import parse_package as engine_parse
    from documatic.utils.config import DocumaticConfig

    tmpdir = tempfile.mkdtemp()
    try:
        pkg_dir = os.path.join(tmpdir, 'testpkg3')
        os.makedirs(pkg_dir)

        with open(os.path.join(pkg_dir, '__init__.py'), 'w') as f:
            f.write('"""Test package 3."""\n')

        with open(os.path.join(pkg_dir, 'hello.py'), 'w') as f:
            f.write('"""Hello module."""\n\ndef say_hello(name: str) -> str:\n    """Say hello."""\n    return f"Hello, {name}"\n')

        config = DocumaticConfig(project_name='testpkg3')
        index = engine_parse(pkg_dir, config=config)

        assert index.project_name == 'testpkg3'
        assert len(index.modules) >= 1

        print("  PASSED: engine integration test")
    finally:
        shutil.rmtree(tmpdir)


if __name__ == '__main__':
    print("Running parser tests...")
    test_docstring_rst()
    test_docstring_google()
    test_docstring_cross_refs()
    test_docstring_empty()
    test_visibility()
    test_decorator_kind()
    test_parse_package()
    test_parse_package_no_dunder()
    test_engine_integration()
    print("\nAll tests passed!")