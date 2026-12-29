"""Check first-party hard dependency direction from declared metadata."""

from pathlib import Path
from typing import Any

from packaging.utils import NormalizedName
import pytest

from bijux_pollenomics.architecture.workspace_metadata import workspace_ownerships
from bijux_pollenomics_dev.ci import distribution_boundaries

REPOSITORY = Path(__file__).resolve().parents[5]


def _workspace(root: Path) -> Path:
    (root / "pyproject.toml").write_bytes((REPOSITORY / "pyproject.toml").read_bytes())
    for owner in workspace_ownerships():
        name = owner["distribution_name"]
        package = root / "packages" / name
        package.mkdir(parents=True)
        (package / "pyproject.toml").write_bytes(
            (REPOSITORY / "packages" / name / "pyproject.toml").read_bytes()
        )
    return root


def test_marked_host_hard_engine_dependency_is_reported(tmp_path: Path) -> None:
    root = _workspace(tmp_path)
    host = root / "packages/bijux-pollenomics/pyproject.toml"
    text = host.read_text()
    host.write_text(
        text.replace(
            "dependencies = [\n",
            "dependencies = [\n    \"bijux-pollenomics-lra; python_version >= '3.11'\",\n",
            1,
        )
    )
    audit = getattr(distribution_boundaries, "audit_declared_dependencies", None)
    assert callable(audit), "hard distribution metadata audit missing"
    violations = audit(root)
    assert len(violations) == 1
    assert violations[0].source_distribution == "bijux-pollenomics"
    assert violations[0].target_distribution == "bijux-pollenomics-lra"
    assert violations[0].kind == "forbidden_conditional_hard_dependency"
    assert violations[0].marker == 'python_version >= "3.11"'


def _set_alias_host_requirement(root: Path, value: str) -> None:
    alias = root / "packages/pollenomics/pyproject.toml"
    original = "bijux-pollenomics>=0.1.5,<1.0"
    content = alias.read_text()
    assert original in content
    alias.write_text(content.replace(original, value, 1))


def test_unrequested_optional_engine_does_not_create_host_hard_edge(
    tmp_path: Path,
) -> None:
    root = _workspace(tmp_path)
    assert distribution_boundaries.audit_declared_dependencies(root) == ()


def test_allowed_alias_extra_without_engine_does_not_create_violation(
    tmp_path: Path,
) -> None:
    root = _workspace(tmp_path)
    _set_alias_host_requirement(root, "bijux-pollenomics[dev]>=0.1.5,<1.0")
    assert distribution_boundaries.audit_declared_dependencies(root) == ()


def test_alias_extra_that_activates_engine_reports_possible_edge(
    tmp_path: Path,
) -> None:
    root = _workspace(tmp_path)
    _set_alias_host_requirement(
        root, "bijux-pollenomics[lra]>=0.1.5,<1.0; sys_platform == 'darwin'"
    )
    violations = distribution_boundaries.audit_declared_dependencies(root)
    activated = [
        item
        for item in violations
        if item.kind == "forbidden_conditional_activated_extra_dependency"
    ]
    assert len(activated) == 1
    assert activated[0].target_distribution == "bijux-pollenomics-lra"
    assert activated[0].via_extra == "bijux-pollenomics[lra]"
    assert activated[0].activation_marker == 'sys_platform == "darwin"'
    assert any(item.kind == "missing_unconditional_dependency" for item in violations)


def test_nested_workspace_extra_cannot_hide_forbidden_engine(tmp_path: Path) -> None:
    root = _workspace(tmp_path)
    _set_alias_host_requirement(root, "bijux-pollenomics[linked]>=0.1.5,<1.0")
    host = root / "packages/bijux-pollenomics/pyproject.toml"
    text = host.read_text()
    marker = "[project.optional-dependencies]\n"
    host.write_text(
        text.replace(marker, marker + 'linked = ["bijux-pollenomics[lra]"]\n', 1)
    )
    violations = distribution_boundaries.audit_declared_dependencies(root)
    assert any(
        item.source_distribution == "pollenomics"
        and item.target_distribution == "bijux-pollenomics-lra"
        and item.kind == "forbidden_nested_extra_dependency"
        and item.via_extra == "bijux-pollenomics[linked] -> bijux-pollenomics[lra]"
        for item in violations
    )


def test_cli_reports_the_nested_extra_witness(tmp_path: Path) -> None:
    import subprocess
    import sys

    root = _workspace(tmp_path)
    _set_alias_host_requirement(root, "bijux-pollenomics[linked]>=0.1.5,<1.0")
    host = root / "packages/bijux-pollenomics/pyproject.toml"
    text = host.read_text()
    marker = "[project.optional-dependencies]\n"
    host.write_text(
        text.replace(marker, marker + 'linked = ["bijux-pollenomics[lra]"]\n', 1)
    )
    result = subprocess.run(
        [
            sys.executable,
            "-B",
            "-m",
            "bijux_pollenomics_dev.ci.distribution_boundaries",
            str(root),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert "forbidden_nested_extra_dependency" in result.stdout
    assert "bijux-pollenomics[linked] -> bijux-pollenomics[lra]" in result.stdout
    assert "activation_requirements=" in result.stdout


def test_cyclic_extra_chain_terminates_and_retains_marker_witness(
    tmp_path: Path,
) -> None:
    root = _workspace(tmp_path)
    _set_alias_host_requirement(
        root, "bijux-pollenomics[linked]>=0.1.5,<1.0; sys_platform == 'darwin'"
    )
    host = root / "packages/bijux-pollenomics/pyproject.toml"
    text = host.read_text()
    marker = "[project.optional-dependencies]\n"
    extras = (
        "linked = [\"bijux-pollenomics[second]; python_version >= '3.11'\"]\n"
        'second = ["bijux-pollenomics[linked]", "bijux-pollenomics[lra]"]\n'
    )
    host.write_text(text.replace(marker, marker + extras, 1))
    violations = distribution_boundaries.audit_declared_dependencies(root)
    nested = [
        item
        for item in violations
        if item.kind == "forbidden_conditional_nested_extra_dependency"
    ]
    assert len(nested) == 1
    item = nested[0]
    assert item.via_extra == (
        "bijux-pollenomics[linked] -> bijux-pollenomics[second] -> bijux-pollenomics[lra]"
    )
    assert len(item.activation_requirements) == 4
    assert 'sys_platform == "darwin"' in item.activation_requirements[0]
    assert 'python_version >= "3.11"' in item.activation_requirements[1]
    assert item.activation_requirements[-1].startswith("bijux-pollenomics-lra")


def test_diamond_reports_unconditional_witness_after_conditional_path() -> None:
    from packaging.requirements import Requirement

    from bijux_pollenomics_dev.ci.distribution_boundaries.declared import (
        _nested_extra_violations,
    )

    projects: dict[NormalizedName, dict[str, Any]] = {
        NormalizedName("host"): {
            "optional-dependencies": {
                "alpha": ['host[shared]; sys_platform == "win32"'],
                "beta": ["host[shared]"],
                "shared": ["engine"],
            }
        },
        NormalizedName("engine"): {},
    }
    owners: dict[NormalizedName, dict[str, Any]] = {
        NormalizedName("alias"): {"role": "alias"},
        NormalizedName("host"): {"role": "host"},
        NormalizedName("engine"): {"role": "engine"},
    }
    violations = _nested_extra_violations(
        projects,
        owners,
        "alias",
        Requirement("host[root]"),
        "root",
        Requirement("host[alpha,beta]"),
    )
    assert {item.kind for item in violations} == {
        "forbidden_conditional_nested_extra_dependency",
        "forbidden_nested_extra_dependency",
    }
    unconditional = next(
        item for item in violations if item.kind == "forbidden_nested_extra_dependency"
    )
    assert unconditional.via_extra == "host[root] -> host[beta] -> host[shared]"
    assert all(
        Requirement(item).marker is None
        for item in unconditional.activation_requirements
    )


def test_marker_state_cycle_stays_finite() -> None:
    from packaging.requirements import Requirement

    from bijux_pollenomics_dev.ci.distribution_boundaries.declared import (
        _nested_extra_violations,
    )

    projects: dict[NormalizedName, dict[str, Any]] = {
        NormalizedName("host"): {
            "optional-dependencies": {
                "alpha": ['host[alpha]; sys_platform == "win32"', "engine"]
            }
        },
        NormalizedName("engine"): {},
    }
    owners: dict[NormalizedName, dict[str, Any]] = {
        NormalizedName("alias"): {"role": "alias"},
        NormalizedName("host"): {"role": "host"},
        NormalizedName("engine"): {"role": "engine"},
    }
    violations = _nested_extra_violations(
        projects,
        owners,
        "alias",
        Requirement("host[root]"),
        "root",
        Requirement("host[alpha]"),
    )
    assert {item.kind for item in violations} == {
        "forbidden_conditional_nested_extra_dependency",
        "forbidden_nested_extra_dependency",
    }
    assert len(violations) == 2


def test_required_alias_host_dependency_must_have_unconditional_declaration(
    tmp_path: Path,
) -> None:
    root = _workspace(tmp_path)
    _set_alias_host_requirement(
        root, "bijux-pollenomics>=0.1.5,<1.0; sys_platform == 'darwin'"
    )
    violations = distribution_boundaries.audit_declared_dependencies(root)
    assert [(item.source_distribution, item.kind) for item in violations] == [
        ("pollenomics", "missing_unconditional_dependency")
    ]


def test_workspace_requirement_names_are_normalized(tmp_path: Path) -> None:
    root = _workspace(tmp_path)
    host = root / "packages/bijux-pollenomics/pyproject.toml"
    text = host.read_text()
    host.write_text(
        text.replace(
            "dependencies = [\n",
            'dependencies = [\n    "BIJUX_POLLENOMICS_LRA>=0.1",\n',
            1,
        )
    )
    violations = distribution_boundaries.audit_declared_dependencies(root)
    assert [(item.target_distribution, item.kind) for item in violations] == [
        ("bijux-pollenomics-lra", "forbidden_hard_dependency")
    ]


def test_real_workspace_declared_dependencies_obey_bounded_policy() -> None:
    assert distribution_boundaries.audit_declared_dependencies(REPOSITORY) == ()


@pytest.mark.parametrize(
    ("source", "dependency", "target"),
    [
        ("bijux-pollenomics", "pollenomics", "pollenomics"),
        ("bijux-pollenomics-lra", "bijux-pollenomics", "bijux-pollenomics"),
        ("bijux-pollenomics-dev", "pollenomics", "pollenomics"),
    ],
)
def test_forbidden_declared_workspace_edge_refuses(
    tmp_path: Path, source: str, dependency: str, target: str
) -> None:
    root = _workspace(tmp_path)
    project = root / "packages" / source / "pyproject.toml"
    text = project.read_text()
    project.write_text(
        text.replace("dependencies = [", f'dependencies = ["{dependency}", ', 1)
    )
    violations = distribution_boundaries.audit_declared_dependencies(root)
    assert [
        (item.source_distribution, item.target_distribution, item.kind)
        for item in violations
    ] == [(source, target, "forbidden_hard_dependency")]


def test_unknown_alias_host_extra_is_not_invented_as_engine_dependency(
    tmp_path: Path,
) -> None:
    root = _workspace(tmp_path)
    _set_alias_host_requirement(root, "bijux-pollenomics[unknown]>=0.1.5,<1.0")
    assert distribution_boundaries.audit_declared_dependencies(root) == ()


def test_invalid_requirement_is_refused_with_project_context(tmp_path: Path) -> None:
    root = _workspace(tmp_path)
    host = root / "packages/bijux-pollenomics/pyproject.toml"
    text = host.read_text()
    host.write_text(
        text.replace("dependencies = [\n", 'dependencies = [\n    "numpy ???",\n', 1)
    )
    with pytest.raises(
        ValueError,
        match="invalid dependency requirement.*bijux-pollenomics/pyproject.toml",
    ):
        distribution_boundaries.audit_declared_dependencies(root)


def test_cli_reports_hard_dependency_refusal(tmp_path: Path) -> None:
    import subprocess
    import sys

    root = _workspace(tmp_path)
    host = root / "packages/bijux-pollenomics/pyproject.toml"
    text = host.read_text()
    host.write_text(
        text.replace(
            "dependencies = [\n", 'dependencies = [\n    "bijux-pollenomics-lra",\n', 1
        )
    )
    result = subprocess.run(
        [
            sys.executable,
            "-B",
            "-m",
            "bijux_pollenomics_dev.ci.distribution_boundaries",
            str(root),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert (
        "bijux-pollenomics -> bijux-pollenomics-lra: forbidden_hard_dependency"
        in result.stdout
    )


def test_direct_extra_entry_marker_is_retained_without_evaluation(
    tmp_path: Path,
) -> None:
    root = _workspace(tmp_path)
    _set_alias_host_requirement(root, "bijux-pollenomics[lra]>=0.1.5,<1.0")
    host = root / "packages/bijux-pollenomics/pyproject.toml"
    text = host.read_text()
    original = "bijux-pollenomics-lra>=0.1.5,<0.3"
    assert original in text
    host.write_text(text.replace(original, original + "; python_version < '3.11'", 1))
    violations = distribution_boundaries.audit_declared_dependencies(root)
    assert len(violations) == 1
    assert violations[0].kind == "forbidden_conditional_activated_extra_dependency"
    assert violations[0].marker == 'python_version < "3.11"'
    assert violations[0].activation_marker == ""


def test_host_self_dependency_is_refused(tmp_path: Path) -> None:
    root = _workspace(tmp_path)
    host = root / "packages/bijux-pollenomics/pyproject.toml"
    text = host.read_text()
    host.write_text(
        text.replace(
            "dependencies = [\n", 'dependencies = [\n    "bijux-pollenomics",\n', 1
        )
    )
    violations = distribution_boundaries.audit_declared_dependencies(root)
    assert [
        (item.source_distribution, item.target_distribution, item.kind)
        for item in violations
    ] == [("bijux-pollenomics", "bijux-pollenomics", "forbidden_hard_dependency")]


@pytest.mark.parametrize("field", ["dependencies", "optional-dependencies"])
@pytest.mark.parametrize(
    "owner",
    [
        "bijux-pollenomics",
        "bijux-pollenomics-dev",
        "bijux-pollenomics-lra",
        "pollenomics",
    ],
)
def test_dynamic_dependency_metadata_refuses_unknown_edges(
    tmp_path: Path, field: str, owner: str
) -> None:
    import re

    root = _workspace(tmp_path)
    project = root / "packages" / owner / "pyproject.toml"
    text = project.read_text()
    assert 'dynamic = ["version"]' in text
    text = text.replace('dynamic = ["version"]', f'dynamic = ["version", "{field}"]', 1)
    if field == "dependencies":
        text, count = re.subn(r"(?m)^dependencies = \[[^\]]*\]", "", text, count=1)
    else:
        text, count = re.subn(
            r"(?ms)^\[project.optional-dependencies\]\n.*?(?=^\[|\Z)", "", text, count=1
        )
    assert count == 1
    project.write_text(text)
    with pytest.raises(ValueError, match=f"{re.escape(owner)}.*dynamic.*{field}"):
        distribution_boundaries.audit_declared_dependencies(root)


def test_unrequested_forbidden_optional_dependency_is_reported(tmp_path: Path) -> None:
    root = _workspace(tmp_path)
    host = root / "packages/bijux-pollenomics/pyproject.toml"
    text = host.read_text()
    marker = "[project.optional-dependencies]\n"
    assert marker in text
    host.write_text(
        text.replace(marker, marker + 'invalid = ["bijux-pollenomics-dev"]\n', 1)
    )
    violations = distribution_boundaries.audit_declared_dependencies(root)
    assert any(
        violation.kind == "forbidden_optional_dependency"
        and violation.source_distribution == "bijux-pollenomics"
        and violation.target_distribution == "bijux-pollenomics-dev"
        for violation in violations
    )


def test_optional_self_alias_preserves_host_engine_discovery(
    tmp_path: Path,
) -> None:
    root = _workspace(tmp_path)
    host = root / "packages/bijux-pollenomics/pyproject.toml"
    text = host.read_text()
    marker = "[project.optional-dependencies]\n"
    assert marker in text
    host.write_text(
        text.replace(marker, marker + 'other = ["bijux-pollenomics[lra]"]\n', 1)
    )
    violations = distribution_boundaries.audit_declared_dependencies(root)
    assert not any(
        violation.kind == "forbidden_optional_dependency"
        and violation.source_distribution == "bijux-pollenomics"
        and violation.target_distribution == "bijux-pollenomics"
        for violation in violations
    )
