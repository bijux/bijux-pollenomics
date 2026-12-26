from __future__ import annotations

from pathlib import Path

import pytest

from bijux_pollenomics.architecture import (
    assert_acyclic_package_imports,
    find_package_import_cycles,
)
from tests.support.repository import REPOSITORY_ROOT

_SOURCE_ROOTS = (
    "packages/bijux-pollenomics/src/bijux_pollenomics",
    "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra",
)


@pytest.mark.parametrize("relative_source", _SOURCE_ROOTS)
def test_runtime_package_has_no_initialization_time_import_cycles(
    relative_source: str,
) -> None:
    source = REPOSITORY_ROOT / relative_source
    assert find_package_import_cycles(source) == ()
    assert_acyclic_package_imports(source)


def test_dependency_audit_reports_eager_cycles_but_not_deferred_imports(
    tmp_path: Path,
) -> None:
    source = tmp_path / "owned_package"
    _write(source / "__init__.py", "")
    _write(source / "first.py", "from . import second\n")
    _write(
        source / "second.py",
        "from typing import TYPE_CHECKING\n"
        "if TYPE_CHECKING:\n"
        "    from . import typing_only\n"
        "from . import first\n"
        "def load_deferred():\n"
        "    from . import deferred\n",
    )
    _write(source / "typing_only.py", "from . import second\n")
    _write(source / "deferred.py", "from . import second\n")

    cycles = find_package_import_cycles(source)

    assert [cycle.modules for cycle in cycles] == [
        ("owned_package.first", "owned_package.second")
    ]
    with pytest.raises(ValueError, match="eager package import cycles"):
        assert_acyclic_package_imports(source)


def test_dependency_audit_requires_an_existing_source_root(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="source root is not a directory"):
        find_package_import_cycles(tmp_path / "missing")


@pytest.mark.parametrize(
    "class_body",
    (
        "    from . import second\n",
        "    if True:\n        from . import second\n",
        "    class Nested:\n        from . import second\n",
    ),
)
def test_class_body_imports_participate_in_eager_cycles(
    tmp_path: Path, class_body: str
) -> None:
    source = tmp_path / "owned_package"
    _write(source / "__init__.py", "")
    _write(source / "first.py", "class Registry:\n" + class_body)
    _write(source / "second.py", "from . import first\n")

    assert [cycle.modules for cycle in find_package_import_cycles(source)] == [
        ("owned_package.first", "owned_package.second")
    ]


def test_imports_in_class_methods_remain_deferred(tmp_path: Path) -> None:
    source = tmp_path / "owned_package"
    _write(source / "__init__.py", "")
    _write(
        source / "first.py",
        "class Registry:\n    def load(self):\n        from . import second\n",
    )
    _write(source / "second.py", "from . import first\n")

    assert find_package_import_cycles(source) == ()


@pytest.mark.parametrize("in_class", (False, True))
def test_type_checking_else_imports_participate_in_eager_cycles(
    tmp_path: Path, in_class: bool
) -> None:
    source = tmp_path / "owned_package"
    _write(source / "__init__.py", "")
    branch = "if TYPE_CHECKING:\n    pass\nelse:\n    from . import second\n"
    if in_class:
        branch = "class Registry:\n" + "".join(
            "    " + line for line in branch.splitlines(keepends=True)
        )
    _write(source / "first.py", "from typing import TYPE_CHECKING\n" + branch)
    _write(source / "second.py", "from . import first\n")

    assert [cycle.modules for cycle in find_package_import_cycles(source)] == [
        ("owned_package.first", "owned_package.second")
    ]


@pytest.mark.parametrize(
    "import_statement",
    (
        "from ._build_version import version",
        "from owned_package._build_version import version",
        "import owned_package._build_version",
        "from .missing.intermediate import version",
    ),
)
def test_missing_explicit_module_does_not_become_root_dependency(
    tmp_path: Path,
    import_statement: str,
) -> None:
    source = tmp_path / "owned_package"
    _write(source / "__init__.py", "from .version import version\n")
    _write(
        source / "version.py",
        f"try:\n    {import_statement}\nexcept ImportError:\n    version = 'unknown'\n",
    )
    assert find_package_import_cycles(source) == ()


@pytest.mark.parametrize(
    "import_statement", ("from . import version", "from owned_package import version")
)
def test_actual_root_attribute_keeps_its_eager_cycle(
    tmp_path: Path,
    import_statement: str,
) -> None:
    source = tmp_path / "owned_package"
    _write(source / "__init__.py", "version = '1'\nfrom . import consumer\n")
    _write(source / "consumer.py", f"{import_statement}\n")
    assert [cycle.modules for cycle in find_package_import_cycles(source)] == [
        ("owned_package", "owned_package.consumer")
    ]


@pytest.mark.parametrize("generated_cycle", (False, True))
def test_installed_generated_module_resolves_to_its_actual_module(
    tmp_path: Path,
    generated_cycle: bool,
) -> None:
    source = tmp_path / "owned_package"
    _write(source / "__init__.py", "from .version import version\n")
    _write(source / "version.py", "from ._build_version import version\n")
    _write(
        source / "_build_version.py",
        "from .version import version\n" if generated_cycle else "version = '1'\n",
    )
    expected = (
        [("owned_package._build_version", "owned_package.version")]
        if generated_cycle
        else []
    )
    assert [cycle.modules for cycle in find_package_import_cycles(source)] == expected


def test_explicit_package_attribute_is_not_redirected_to_a_same_named_file(
    tmp_path: Path,
) -> None:
    source = tmp_path / "owned_package"
    _write(source / "__init__.py", "version = '1'\nfrom . import consumer\n")
    _write(source / "consumer.py", "from owned_package import version\n")
    _write(source / "version.py", "unrelated = 'a child with the same name'\n")
    assert [cycle.modules for cycle in find_package_import_cycles(source)] == [
        ("owned_package", "owned_package.consumer")
    ]


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_forbidden_distribution_import_is_reported_without_a_cycle(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics.architecture import dependencies

    audit = getattr(dependencies, "find_forbidden_distribution_imports", None)
    assert callable(audit), "distribution import boundary audit is missing"
    source = _workspace_fixture(tmp_path)
    host = source / "packages/bijux-pollenomics/src/bijux_pollenomics"
    _write(host / "unsafe.py", "def load():\n    import bijux_pollenomics_lra.api\n")
    assert find_package_import_cycles(host) == ()
    violations = audit(source)
    assert len(violations) == 1
    assert violations[0].importer == "bijux_pollenomics.unsafe"
    assert violations[0].importee == "bijux_pollenomics_lra.api"
    assert violations[0].line == 2


def _workspace_fixture(root: Path) -> Path:
    from bijux_pollenomics.architecture.workspace_metadata import workspace_ownerships

    (root / "pyproject.toml").write_bytes(
        (REPOSITORY_ROOT / "pyproject.toml").read_bytes()
    )
    for item in workspace_ownerships():
        name, module = item["distribution_name"], item["owner_package"]
        package = root / "packages" / name
        package.mkdir(parents=True)
        (package / "pyproject.toml").write_bytes(
            (REPOSITORY_ROOT / "packages" / name / "pyproject.toml").read_bytes()
        )
        _write(package / "src" / module / "__init__.py", "")
    return root


@pytest.mark.parametrize(
    "owner,target",
    [
        ("bijux-pollenomics", "bijux_pollenomics_dev"),
        ("bijux-pollenomics", "bijux_pollenomics_lra"),
        ("bijux-pollenomics", "pollenomics"),
        ("bijux-pollenomics-lra", "bijux_pollenomics"),
        ("bijux-pollenomics-lra", "bijux_pollenomics_dev"),
        ("bijux-pollenomics-lra", "pollenomics"),
        ("pollenomics", "bijux_pollenomics_dev"),
        ("pollenomics", "bijux_pollenomics_lra"),
        ("bijux-pollenomics-dev", "pollenomics"),
    ],
)
def test_distribution_audit_rejects_forbidden_static_edges(
    tmp_path: Path, owner: str, target: str
) -> None:
    from bijux_pollenomics.architecture.dependencies import (
        find_forbidden_distribution_imports,
    )

    root = _workspace_fixture(tmp_path)
    module = owner.replace("-", "_")
    _write(
        root / "packages" / owner / "src" / module / "edges.py",
        f"if False:\n    from {target}.inner import member\n",
    )
    violations = find_forbidden_distribution_imports(root)
    assert len(violations) == 1
    assert violations[0].source_distribution == owner
    assert violations[0].importee == target + ".inner"
    assert violations[0].line == 2


def test_distribution_audit_accepts_declared_edges_and_ignores_dynamic_imports(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics.architecture.dependencies import (
        find_forbidden_distribution_imports,
    )

    root = _workspace_fixture(tmp_path)
    _write(
        root / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/edges.py",
        "import bijux_pollenomics, bijux_pollenomics_lra.api\n",
    )
    _write(
        root / "packages/pollenomics/src/pollenomics/edges.py",
        "from bijux_pollenomics import architecture\n",
    )
    _write(
        root / "packages/bijux-pollenomics/src/bijux_pollenomics/edges.py",
        "__import__('bijux_pollenomics_lra')\n",
    )
    assert find_forbidden_distribution_imports(root) == ()


def test_checkout_obeys_distribution_import_boundaries() -> None:
    from bijux_pollenomics.architecture.dependencies import (
        find_forbidden_distribution_imports,
    )

    assert find_forbidden_distribution_imports(REPOSITORY_ROOT) == ()


def test_distribution_audit_identifies_multiple_import_targets_and_type_guards(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics.architecture.dependencies import (
        find_forbidden_distribution_imports,
    )

    root = _workspace_fixture(tmp_path)
    _write(
        root / "packages/bijux-pollenomics/src/bijux_pollenomics/edges.py",
        "from typing import TYPE_CHECKING\n"
        "if TYPE_CHECKING:\n"
        "    import pathlib, bijux_pollenomics_lra.api as engine, pollenomics\n",
    )
    observed = find_forbidden_distribution_imports(root)
    assert [(item.importee, item.line) for item in observed] == [
        ("bijux_pollenomics_lra.api", 3),
        ("pollenomics", 3),
    ]
    assert all(
        item.source_path.endswith("bijux_pollenomics/edges.py") for item in observed
    )


def test_distribution_audit_refuses_symbolic_source_directory(tmp_path: Path) -> None:
    from bijux_pollenomics.architecture.dependencies import (
        find_forbidden_distribution_imports,
    )

    root = _workspace_fixture(tmp_path)
    owner = root / "packages/bijux-pollenomics/src/bijux_pollenomics"
    outside = root / "outside"
    outside.mkdir()
    (outside / "edge.py").write_text("import bijux_pollenomics_lra\n")
    (owner / "alias").symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="symbolic source directory"):
        find_forbidden_distribution_imports(root)


def test_distribution_audit_refuses_undeclared_alias_host_dependency(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics.architecture.dependencies import (
        find_forbidden_distribution_imports,
    )

    root = _workspace_fixture(tmp_path)
    project = root / "packages/pollenomics/pyproject.toml"
    content = project.read_text()
    dependency = '    "bijux-pollenomics>=0.1.5,<1.0",\n'
    assert dependency in content
    project.write_text(content.replace(dependency, "", 1))
    with pytest.raises(ValueError, match="alias dependencies"):
        find_forbidden_distribution_imports(root)


def test_distribution_audit_detects_from_root_import(tmp_path: Path) -> None:
    from bijux_pollenomics.architecture.dependencies import (
        find_forbidden_distribution_imports,
    )

    root = _workspace_fixture(tmp_path)
    _write(
        root / "packages/bijux-pollenomics/src/bijux_pollenomics/edges.py",
        "from bijux_pollenomics_lra import api\n",
    )
    violations = find_forbidden_distribution_imports(root)
    assert [(item.importee, item.line) for item in violations] == [
        ("bijux_pollenomics_lra", 1)
    ]


def test_distribution_audit_refuses_symbolic_or_unparseable_source(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics.architecture.dependencies import (
        find_forbidden_distribution_imports,
    )

    root = _workspace_fixture(tmp_path)
    owner = root / "packages/bijux-pollenomics/src/bijux_pollenomics"
    outside = root / "external.py"
    outside.write_text("import bijux_pollenomics_lra\n")
    edge = owner / "edge.py"
    edge.symlink_to(outside)
    with pytest.raises(ValueError, match="symbolic"):
        find_forbidden_distribution_imports(root)
    edge.unlink()
    edge.write_text("def invalid(:\n")
    with pytest.raises(SyntaxError, match="invalid syntax"):
        find_forbidden_distribution_imports(root)


@pytest.mark.parametrize(
    "replacement",
    [
        "",
        "packages = []",
        'packages = ["src/bijux_pollenomics", "src/bijux_pollenomics"]',
        'packages = ["src/bijux_pollenomics", "src/pollenomics"]',
    ],
)
def test_distribution_audit_refuses_invalid_wheel_import_roots(
    tmp_path: Path, replacement: str
) -> None:
    from bijux_pollenomics.architecture.dependencies import (
        find_forbidden_distribution_imports,
    )

    root = _workspace_fixture(tmp_path)
    project = root / "packages/bijux-pollenomics/pyproject.toml"
    text = project.read_text()
    original = 'packages = ["src/bijux_pollenomics"]'
    assert original in text
    project.write_text(text.replace(original, replacement))
    with pytest.raises(ValueError, match="wheel import roots"):
        find_forbidden_distribution_imports(root)


def test_distribution_audit_refuses_missing_source_root(tmp_path: Path) -> None:
    from bijux_pollenomics.architecture.dependencies import (
        find_forbidden_distribution_imports,
    )

    root = _workspace_fixture(tmp_path)
    init = root / "packages/bijux-pollenomics/src/bijux_pollenomics/__init__.py"
    init.unlink()
    with pytest.raises(ValueError, match="bijux_pollenomics/__init__.py"):
        find_forbidden_distribution_imports(root)


def test_distribution_audit_refuses_unrecognized_wheel_configuration(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics.architecture.dependencies import (
        find_forbidden_distribution_imports,
    )

    root = _workspace_fixture(tmp_path)
    project = root / "packages/bijux-pollenomics/pyproject.toml"
    text = project.read_text()
    section = "[tool.hatch.build.targets.wheel]"
    assert section in text
    project.write_text(text.replace(section, "[tool.hatch.build.targets.other]"))
    with pytest.raises(ValueError, match="wheel import roots.*bijux-pollenomics"):
        find_forbidden_distribution_imports(root)


def test_distribution_audit_refuses_duplicate_declared_owner(tmp_path: Path) -> None:
    from bijux_pollenomics.architecture.dependencies import (
        find_forbidden_distribution_imports,
    )

    root = _workspace_fixture(tmp_path)
    project = root / "pyproject.toml"
    text = project.read_text()
    original = '    "pollenomics",\n'
    assert original in text
    project.write_text(text.replace(original, '    "bijux-pollenomics",\n', 1))
    with pytest.raises(ValueError, match="duplicate workspace distribution"):
        find_forbidden_distribution_imports(root)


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
