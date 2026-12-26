"""Import identity and cycle diagnostics preserve actual graph structure."""

from pathlib import Path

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
