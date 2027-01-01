from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from bijux_pollenomics.architecture import (
    assert_repository_topology,
    audit_repository_topology,
    repository_topology_policy,
)
from tests.support.repository import REPOSITORY_ROOT

_SOURCE_ROOT = REPOSITORY_ROOT / "packages/bijux-pollenomics/src/bijux_pollenomics"
_UNIT_TEST_ROOT = REPOSITORY_ROOT / "packages/bijux-pollenomics/tests/unit"


def test_repository_source_and_unit_test_trees_satisfy_topology_policy() -> None:
    assert audit_repository_topology(_SOURCE_ROOT, _UNIT_TEST_ROOT) == ()
    assert_repository_topology(_SOURCE_ROOT, _UNIT_TEST_ROOT)


def test_optional_engine_uses_the_same_topology_limits_and_ownership_rules() -> None:
    engine = REPOSITORY_ROOT / "packages/bijux-pollenomics-lra"
    policy = replace(
        repository_topology_policy(),
        source_root_files=("__init__.py", "api.py", "version.py", "_build_version.py"),
        package_facades=(),
        unit_test_domains=(),
    )
    assert (
        audit_repository_topology(
            engine / "src/bijux_pollenomics_lra", engine / "tests/unit", policy=policy
        )
        == ()
    )


def test_topology_policy_keeps_public_facades_narrow_and_packages_bounded() -> None:
    policy = repository_topology_policy()

    assert policy.maximum_direct_modules == 10
    assert policy.maximum_direct_test_modules == 10
    assert policy.maximum_source_module_lines == 540
    assert policy.maximum_unit_test_module_lines == 480
    assert policy.forbidden_package_names == frozenset(
        {
            "common",
            "foundation",
            "helpers",
            "misc",
            "pipeline",
            "shared",
            "temporary",
            "utils",
        }
    )
    assert {
        facade.package: facade.allowed_files for facade in policy.package_facades
    } == {
        "adna": ("__init__.py", "api.py"),
        "analysis": ("__init__.py",),
        "collection": ("__init__.py", "api.py"),
    }
    assert {
        ownership.test_domain: ownership.source_path
        for ownership in policy.unit_test_domains
    } == {"configuration": "config.py"}


def test_topology_audit_reports_all_structural_failure_classes(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source"
    tests = tmp_path / "unit"
    _write(source / "__init__.py", "")
    _write(source / "leaked.py", "")
    _write(source / "adna/__init__.py", "")
    _write(source / "adna/unowned.py", "")
    _write(source / "adna/broken.py", "from ..missing.owner import thing\n")
    _write(source / "analysis/__init__.py", "")
    _write(source / "collection/__init__.py", "")
    _write(source / "shared/__init__.py", "")
    _write(source / "unmarked/behavior.py", "")
    _write(source / "wild/__init__.py", "from sibling import *\n")
    _write(source / "oversized/__init__.py", "\n" * 681)
    for index in range(11):
        _write(source / f"crowded/behavior_{index}.py", "")
    _write(tests / "test_flat.py", "")
    _write(tests / "orphan/test_behavior.py", "")
    _write(tests / "adna/__init__.py", "")
    _write(tests / "adna/crowded/__init__.py", "")
    _write(
        tests / "adna/oversized/test_behavior.py",
        "from tests.unit.adna.conftest import evidence_fixture\n" + "\n" * 611,
    )
    for index in range(11):
        _write(tests / f"adna/crowded/test_behavior_{index}.py", "")

    violations = audit_repository_topology(source, tests)

    assert {violation.code for violation in violations} == {
        "ambiguous_package_name",
        "conftest_import",
        "crowded_package",
        "crowded_test_package",
        "facade_module_leak",
        "flat_unit_test",
        "missing_package_marker",
        "missing_test_package_marker",
        "oversized_source_module",
        "oversized_unit_test_module",
        "source_root_module_leak",
        "unmirrored_unit_test_domain",
        "unresolved_relative_import",
        "wildcard_package_export",
    }
    with pytest.raises(ValueError, match="repository topology violations"):
        assert_repository_topology(source, tests)


def test_topology_audit_requires_existing_roots(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="source root is not a directory"):
        audit_repository_topology(tmp_path / "missing-source", tmp_path)


def test_empty_source_cannot_be_reported_as_topology_compliant(tmp_path: Path) -> None:
    source = tmp_path / "source"
    tests = tmp_path / "unit"
    source.mkdir()
    tests.mkdir()
    # A cached or generated Python file is not an owned source inventory.
    _write(source / "__pycache__/artifact.py", "")
    policy = replace(
        repository_topology_policy(),
        package_facades=(),
        unit_test_domains=(),
        source_root_files=(),
    )
    assert [
        item.code for item in audit_repository_topology(source, tests, policy=policy)
    ] == ["empty_source_inventory"]
    with pytest.raises(ValueError, match="empty_source_inventory"):
        assert_repository_topology(source, tests, policy=policy)


@pytest.mark.parametrize(
    ("module_path", "statement"),
    [
        ("__init__.py", "from .. import item"),
        ("feature.py", "from .. import item"),
        ("nested/feature.py", "from ... import item"),
        ("nested/__init__.py", "from ... import item"),
    ],
)
def test_moduleless_relative_import_above_package_is_reported(
    tmp_path: Path, module_path: str, statement: str
) -> None:
    source = tmp_path / "source"
    tests = tmp_path / "unit"
    tests.mkdir()
    _write(source / "__init__.py", "")
    if module_path.startswith("nested/") and module_path != "nested/__init__.py":
        _write(source / "nested/__init__.py", "")
    _write(source / module_path, statement + "\n")

    violations = audit_repository_topology(source, tests)

    assert [
        item.path for item in violations if item.code == "unresolved_relative_import"
    ] == [module_path]


def test_moduleless_relative_imports_can_reference_package_attributes(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source"
    tests = tmp_path / "unit"
    tests.mkdir()
    _write(source / "__init__.py", "item = 1\nfrom . import item\n")
    _write(
        source / "nested/__init__.py", "item = 2\nfrom .. import item as parent_item\n"
    )
    _write(source / "nested/feature.py", "from . import item\nfrom .. import item\n")

    violations = audit_repository_topology(source, tests)

    assert not [
        item for item in violations if item.code == "unresolved_relative_import"
    ]


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
