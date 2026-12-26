"""Import identity and cycle diagnostics preserve actual graph structure."""

from pathlib import Path
import subprocess
import sys

import pytest

from bijux_pollenomics.architecture import (
    assert_acyclic_package_imports,
    find_package_import_cycles,
)


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_deep_acyclic_import_chain_does_not_exhaust_python_stack(
    tmp_path: Path,
) -> None:
    source = tmp_path / "owned_package"
    _write(source / "__init__.py", "")
    for index in range(1006):
        content = f"import owned_package.node_{index + 1}\n" if index < 1005 else ""
        _write(source / f"node_{index}.py", content)
    assert find_package_import_cycles(source) == ()


def test_module_and_package_collision_is_not_silently_overwritten(
    tmp_path: Path,
) -> None:
    source = tmp_path / "owned_package"
    _write(source / "__init__.py", "")
    _write(source / "child.py", "")
    _write(source / "child" / "__init__.py", "")
    with pytest.raises(
        ValueError, match="ambiguous module identity owned_package.child"
    ):
        find_package_import_cycles(source)


def test_reported_cycle_witness_follows_actual_directed_imports(tmp_path: Path) -> None:
    source = tmp_path / "owned_package"
    _write(source / "__init__.py", "")
    _write(source / "a.py", "import owned_package.c\n")
    _write(source / "b.py", "import owned_package.a\n")
    _write(source / "c.py", "import owned_package.b\n")
    cycles = find_package_import_cycles(source)
    assert cycles[0].modules == (
        "owned_package.a",
        "owned_package.b",
        "owned_package.c",
    )
    assert cycles[0].witness == (
        "owned_package.a",
        "owned_package.c",
        "owned_package.b",
        "owned_package.a",
    )
    with pytest.raises(
        ValueError,
        match=r"owned_package\.a -> owned_package\.c -> owned_package\.b -> owned_package\.a",
    ):
        assert_acyclic_package_imports(source)


@pytest.mark.parametrize(
    "statement", ["from owned_package.sub import child", "from .sub import child"]
)
def test_provable_from_package_child_cycle_is_detected(
    tmp_path: Path, statement: str
) -> None:
    source = tmp_path / "owned_package"
    _write(source / "__init__.py", "")
    _write(source / "sub" / "__init__.py", "")
    _write(source / "first.py", statement + "\nmarker = 1\n")
    _write(source / "sub" / "child.py", "from owned_package.first import marker\n")
    assert [cycle.modules for cycle in find_package_import_cycles(source)] == [
        ("owned_package.first", "owned_package.sub.child")
    ]
    result = subprocess.run(
        [sys.executable, "-c", "import owned_package.first"],
        cwd=tmp_path,
        env={"PYTHONPATH": str(tmp_path), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "partially initialized module" in result.stderr


@pytest.mark.parametrize(
    "export",
    [
        "child = 42\n",
        "def __getattr__(name):\n    return 42\n",
        "__getattr__ = lambda name: 42\n",
        "globals()['child'] = 42\n",
        "match 42:\n    case child:\n        pass\n",
        "values = [(child := 42) for _ in [1]]\n",
        "class Registry:\n    globals()['child'] = 42\n",
        "def register(item):\n    globals()['child'] = 42\n    return item\n@register\ndef helper():\n    pass\n",
        "def install():\n    globals()['child'] = 42\n    return object\ndef exported(*args: install()):\n    pass\n",
        "def install():\n    globals()['child'] = 42\n    return object\ndef exported(**kwargs: install()):\n    pass\n",
    ],
)
def test_package_attribute_does_not_imply_shadowed_child_import(
    tmp_path: Path, export: str
) -> None:
    source = tmp_path / "owned_package"
    _write(source / "__init__.py", "")
    _write(source / "sub" / "__init__.py", export)
    _write(source / "first.py", "from owned_package.sub import child\n")
    _write(source / "sub" / "child.py", "raise RuntimeError('child should not load')\n")
    assert find_package_import_cycles(source) == ()
    result = subprocess.run(
        [sys.executable, "-c", "import owned_package.first"],
        cwd=tmp_path,
        env={"PYTHONPATH": str(tmp_path), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_package_relative_alias_remains_an_ambiguous_attribute(tmp_path: Path) -> None:
    source = tmp_path / "owned_package"
    _write(source / "__init__.py", "")
    _write(source / "sub" / "__init__.py", "from . import other as child\n")
    _write(source / "sub" / "other.py", "")
    _write(source / "first.py", "from owned_package.sub import child\n")
    _write(source / "sub" / "child.py", "import owned_package.first\n")
    assert find_package_import_cycles(source) == ()


def test_type_only_from_package_child_does_not_create_a_cycle(tmp_path: Path) -> None:
    source = tmp_path / "owned_package"
    _write(source / "__init__.py", "")
    _write(source / "sub" / "__init__.py", "")
    _write(
        source / "first.py",
        "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from .sub import child\n",
    )
    _write(source / "sub" / "child.py", "import owned_package.first\n")
    assert find_package_import_cycles(source) == ()


def test_namespace_package_child_import_uses_canonical_module_name(
    tmp_path: Path,
) -> None:
    source = tmp_path / "owned_package"
    _write(source / "__init__.py", "")
    _write(source / "first.py", "from .namespace import child\n")
    _write(source / "namespace" / "child.py", "import owned_package.first\n")
    assert [cycle.modules for cycle in find_package_import_cycles(source)] == [
        ("owned_package.first", "owned_package.namespace.child")
    ]


def test_topology_reports_collision_and_keeps_namespace_policy_distinct(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics.architecture.topology import audit_repository_topology

    source = tmp_path / "owned_package"
    tests = tmp_path / "tests"
    tests.mkdir()
    _write(source / "__init__.py", "")
    _write(source / "child.py", "")
    _write(source / "child" / "__init__.py", "")
    violations = audit_repository_topology(source, tests)
    assert any(item.code == "ambiguous_module_identity" for item in violations)

    (source / "child.py").unlink()
    _write(source / "namespace" / "item.py", "")
    assert find_package_import_cycles(source) == ()
    violations = audit_repository_topology(source, tests)
    assert any(
        item.code == "missing_package_marker" and item.path == "namespace"
        for item in violations
    )


def test_conditional_witness_edges_are_reported_without_hiding_possible_cycle(
    tmp_path: Path,
) -> None:
    source = tmp_path / "owned_package"
    _write(source / "__init__.py", "")
    _write(source / "a.py", "if runtime_condition:\n    import owned_package.b\n")
    _write(source / "b.py", "import owned_package.a\n")
    cycle = find_package_import_cycles(source)[0]
    assert cycle.conditional_edges == (("owned_package.a", "owned_package.b"),)
    assert cycle.as_record()["conditional_edges"] == [
        ["owned_package.a", "owned_package.b"]
    ]
    with pytest.raises(ValueError, match="conditional edges"):
        assert_acyclic_package_imports(source)


def test_unconditional_duplicate_takes_precedence_over_conditional_edge(
    tmp_path: Path,
) -> None:
    source = tmp_path / "owned_package"
    _write(source / "__init__.py", "")
    _write(
        source / "a.py",
        "if runtime_condition:\n    import owned_package.b\nimport owned_package.b\n",
    )
    _write(source / "b.py", "import owned_package.a\n")
    assert find_package_import_cycles(source)[0].conditional_edges == ()


def test_module_file_cannot_silently_shadow_namespace_descendant(
    tmp_path: Path,
) -> None:
    source = tmp_path / "owned_package"
    _write(source / "__init__.py", "")
    _write(source / "child.py", "")
    _write(source / "child" / "nested.py", "")
    with pytest.raises(
        ValueError, match="non-package module owned_package.child shadows descendant"
    ):
        find_package_import_cycles(source)


def test_deferred_function_local_does_not_shadow_package_child(tmp_path: Path) -> None:
    source = tmp_path / "owned_package"
    _write(source / "__init__.py", "")
    _write(
        source / "sub" / "__init__.py",
        "def helper():\n    child = 42\n    return child\n",
    )
    _write(source / "first.py", "from .sub import child\nmarker = 1\n")
    _write(source / "sub" / "child.py", "from owned_package.first import marker\n")
    assert [cycle.modules for cycle in find_package_import_cycles(source)] == [
        ("owned_package.first", "owned_package.sub.child")
    ]
    result = subprocess.run(
        [sys.executable, "-c", "import owned_package.first"],
        cwd=tmp_path,
        env={"PYTHONPATH": str(tmp_path), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "partially initialized module" in result.stderr


def test_called_local_helper_remains_ambiguous(tmp_path: Path) -> None:
    source = tmp_path / "owned_package"
    _write(source / "__init__.py", "")
    _write(
        source / "sub" / "__init__.py",
        "def helper():\n    global child\n    child = 42\nhelper()\n",
    )
    _write(source / "first.py", "from .sub import child\n")
    _write(source / "sub" / "child.py", "import owned_package.first\n")
    assert find_package_import_cycles(source) == ()


@pytest.mark.parametrize(
    "initializer",
    ["class Registry:\n    child = 42\n", "values = [child for child in ()]\n"],
)
def test_class_and_comprehension_locals_do_not_shadow_package_child(
    tmp_path: Path, initializer: str
) -> None:
    source = tmp_path / "owned_package"
    _write(source / "__init__.py", "")
    _write(source / "sub" / "__init__.py", initializer)
    _write(source / "first.py", "from .sub import child\nmarker = 1\n")
    _write(source / "sub" / "child.py", "from owned_package.first import marker\n")
    assert [cycle.modules for cycle in find_package_import_cycles(source)] == [
        ("owned_package.first", "owned_package.sub.child")
    ]
    result = subprocess.run(
        [sys.executable, "-c", "import owned_package.first"],
        cwd=tmp_path,
        env={"PYTHONPATH": str(tmp_path), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "partially initialized module" in result.stderr


def test_exception_alias_is_retained_as_ambiguous_package_binding(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics.architecture.import_graph.bindings import package_bindings

    initializer = tmp_path / "__init__.py"
    _write(
        initializer,
        "try:\n    raise ValueError()\nexcept ValueError as child:\n    pass\n",
    )
    names, _ = package_bindings(initializer)
    assert "child" in names
