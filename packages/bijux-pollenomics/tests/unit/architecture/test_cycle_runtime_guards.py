"""Runtime flags named TYPE_CHECKING are not necessarily typing guards."""

import os
from pathlib import Path
import subprocess
import sys

import pytest

from bijux_pollenomics.architecture.dependencies import find_package_import_cycles


@pytest.mark.parametrize("class_body", [False, True])
def test_runtime_attribute_type_checking_branch_is_a_possible_eager_cycle(
    tmp_path: Path, class_body: bool
) -> None:
    package = tmp_path / "runtime_guard_package"
    package.mkdir()
    (package / "__init__.py").write_text("")
    body = "if policy.TYPE_CHECKING:\n    from . import second\n"
    if class_body:
        body = "class Example:\n" + "".join(
            "    " + line for line in body.splitlines(keepends=True)
        )
    (package / "first.py").write_text(
        "from types import SimpleNamespace\npolicy = SimpleNamespace(TYPE_CHECKING=True)\n"
        + body
        + "marker = 1\n"
    )
    (package / "second.py").write_text("from .first import marker\n")
    expected = (("runtime_guard_package.first", "runtime_guard_package.second"),)
    assert tuple(c.modules for c in find_package_import_cycles(package)) == expected
    result = subprocess.run(
        [sys.executable, "-c", "import runtime_guard_package.first"],
        cwd=tmp_path,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(tmp_path)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "partially initialized module" in result.stderr


def test_typing_module_guard_still_excludes_type_only_import(tmp_path: Path) -> None:
    package = tmp_path / "runtime_guard_package"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "first.py").write_text(
        "import typing\nif typing.TYPE_CHECKING:\n    from . import second\n"
    )
    (package / "second.py").write_text("from . import first\n")
    assert find_package_import_cycles(package) == ()


@pytest.mark.parametrize(
    "declaration,guard",
    [
        ("import typing as _typing\n", "_typing.TYPE_CHECKING"),
        ("from typing import TYPE_CHECKING as tc\n", "tc"),
    ],
)
def test_unshadowed_typing_alias_does_not_create_a_cycle(
    tmp_path: Path, declaration: str, guard: str
) -> None:
    package = tmp_path / "runtime_guard_package"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "first.py").write_text(
        declaration + f"if {guard}:\n    from . import second\nmarker = 1\n"
    )
    (package / "second.py").write_text("from .first import marker\n")
    assert find_package_import_cycles(package) == ()


@pytest.mark.parametrize(
    "declaration,guard",
    [
        ("TYPE_CHECKING = True\n", "TYPE_CHECKING"),
        (
            "from types import SimpleNamespace\ntyping = SimpleNamespace(TYPE_CHECKING=True)\n",
            "typing.TYPE_CHECKING",
        ),
        (
            "import typing as _typing\nfrom types import SimpleNamespace\n_typing = SimpleNamespace(TYPE_CHECKING=True)\n",
            "_typing.TYPE_CHECKING",
        ),
        ("from typing import TYPE_CHECKING\nTYPE_CHECKING = True\n", "TYPE_CHECKING"),
        ("import typing\ntyping.TYPE_CHECKING = True\n", "typing.TYPE_CHECKING"),
    ],
)
def test_rebound_typing_guards_remain_possible_eager_imports(
    tmp_path: Path, declaration: str, guard: str
) -> None:
    package = tmp_path / "runtime_guard_package"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "first.py").write_text(
        declaration + f"if {guard}:\n    from . import second\nmarker = 1\n"
    )
    (package / "second.py").write_text("from .first import marker\n")
    assert tuple(c.modules for c in find_package_import_cycles(package)) == (
        ("runtime_guard_package.first", "runtime_guard_package.second"),
    )


def test_existing_typing_alias_guards_are_not_eager() -> None:
    import ast

    from bijux_pollenomics.architecture.dependencies import (
        _module_initialization_imports,
    )

    repository = Path(__file__).resolve().parents[5]
    base = repository / "packages/bijux-pollenomics/src/bijux_pollenomics"
    for path in (
        base / "__init__.py",
        base / "collection/__init__.py",
        base / "reporting/__init__.py",
        base / "collection/sources/neotoma/__init__.py",
    ):
        syntax = ast.parse(path.read_bytes(), filename=str(path))
        guarded = next(
            node
            for node in syntax.body
            if isinstance(node, ast.If)
            and isinstance(node.test, ast.Attribute)
            and isinstance(node.test.value, ast.Name)
            and node.test.value.id == "_typing"
            and node.test.attr == "TYPE_CHECKING"
        )
        guarded_imports = {
            id(node)
            for node in ast.walk(guarded)
            if isinstance(node, (ast.Import, ast.ImportFrom))
        }
        assert guarded_imports
        assert not guarded_imports.intersection(
            id(node) for node in _module_initialization_imports(syntax)
        )


def test_class_local_shadowing_is_not_assumed_to_be_typing(tmp_path: Path) -> None:
    package = tmp_path / "runtime_guard_package"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "first.py").write_text(
        "import typing as _typing\nfrom types import SimpleNamespace\n"
        "class Example:\n    _typing = SimpleNamespace(TYPE_CHECKING=True)\n"
        "    if _typing.TYPE_CHECKING:\n        from . import second\nmarker = 1\n"
    )
    (package / "second.py").write_text("from .first import marker\n")
    assert tuple(c.modules for c in find_package_import_cycles(package)) == (
        ("runtime_guard_package.first", "runtime_guard_package.second"),
    )


def test_typing_module_mutation_invalidates_all_import_aliases(tmp_path: Path) -> None:
    package = tmp_path / "runtime_guard_package"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "first.py").write_text(
        "import typing\nimport typing as _typing\ntyping.TYPE_CHECKING = True\n"
        "if _typing.TYPE_CHECKING:\n    from . import second\nmarker = 1\n"
    )
    (package / "second.py").write_text("from .first import marker\n")
    assert tuple(c.modules for c in find_package_import_cycles(package)) == (
        ("runtime_guard_package.first", "runtime_guard_package.second"),
    )


def test_assignment_alias_mutating_typing_flag_is_conservative(tmp_path: Path) -> None:
    package = tmp_path / "runtime_guard_package"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "first.py").write_text(
        "import typing as t\nalias = t\nalias.TYPE_CHECKING = True\n"
        "if t.TYPE_CHECKING:\n    from . import second\nmarker = 1\n"
    )
    (package / "second.py").write_text("from .first import marker\n")
    assert tuple(c.modules for c in find_package_import_cycles(package)) == (
        ("runtime_guard_package.first", "runtime_guard_package.second"),
    )


def test_unrelated_attribute_write_may_produce_a_conservative_cycle(
    tmp_path: Path,
) -> None:
    package = tmp_path / "runtime_guard_package"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "first.py").write_text(
        "import typing\nfrom types import SimpleNamespace\n"
        "policy = SimpleNamespace()\npolicy.TYPE_CHECKING = False\n"
        "if typing.TYPE_CHECKING:\n    from . import second\nmarker = 1\n"
    )
    (package / "second.py").write_text("from .first import marker\n")
    assert tuple(c.modules for c in find_package_import_cycles(package)) == (
        ("runtime_guard_package.first", "runtime_guard_package.second"),
    )
    result = subprocess.run(
        [sys.executable, "-c", "import runtime_guard_package.first"],
        cwd=tmp_path,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(tmp_path)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
