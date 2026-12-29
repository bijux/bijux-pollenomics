from __future__ import annotations

from pathlib import Path

from bijux_pollenomics.architecture import build_repository_architecture_contract


def test_repository_architecture_contract_exposes_lifecycle_and_package_split() -> None:
    contract = build_repository_architecture_contract()

    assert [stage.stage_key for stage in contract.lifecycle_stages] == [
        "runtime_commands",
        "source_collection",
        "evidence_normalization",
        "evidence_review",
        "publication_assembly",
        "public_artifact_writing",
    ]
    assert [stage.stage_key for stage in contract.animal_adna_stages] == [
        "animal_adna_intake",
        "animal_adna_extraction",
        "animal_adna_normalization",
        "animal_adna_validation",
        "animal_adna_publication",
    ]
    package_roles = {
        contract.distribution_name: contract.responsibility
        for contract in contract.package_split
    }
    assert package_roles["bijux-pollenomics"].startswith("canonical runtime")
    assert package_roles["bijux-pollenomics-dev"].startswith("maintainer checks")
    assert package_roles["pollenomics"].startswith("compatibility alias")


def test_repository_architecture_contract_connects_code_data_and_docs_roots() -> None:
    contract = build_repository_architecture_contract()

    surface_map = {
        surface.surface_key: surface.repository_path
        for surface in contract.cross_tree_surfaces
    }
    assert surface_map == {
        "tracked_source_state": "data/",
        "public_publication_state": "docs/report/",
        "reader_explanation_state": "docs/",
    }
    assert set(contract.allowed_broad_boundaries) == {
        "architecture",
        "core",
        "governance",
    }


def test_repository_contract_includes_optional_lra_distribution() -> None:
    contract = build_repository_architecture_contract()
    roles = {
        item.distribution_name: item.owner_package for item in contract.package_split
    }
    engine = next(
        item
        for item in contract.package_split
        if item.distribution_name == "bijux-pollenomics-lra"
    )
    assert engine.responsibility.startswith("Governed REVEALS")
    assert engine.forbidden_ownership == (
        "canonical host runtime",
        "compatibility alias",
    )
    assert roles == {
        "bijux-pollenomics": "bijux_pollenomics",
        "bijux-pollenomics-dev": "bijux_pollenomics_dev",
        "bijux-pollenomics-lra": "bijux_pollenomics_lra",
        "pollenomics": "pollenomics",
    }


def test_workspace_membership_rejects_duplicate_and_path_escape() -> None:
    import pytest

    from bijux_pollenomics.architecture.workspace_metadata import project_members

    for names in ('["host", "host"]', '["../outside"]'):
        with pytest.raises(ValueError):
            project_members(f"[tool.bijux_pollenomics]\npackages = {names}\n".encode())


def test_workspace_roles_reject_missing_or_ambiguous_markers() -> None:
    from pathlib import Path

    import pytest

    from bijux_pollenomics.architecture.workspace_metadata import (
        ownerships,
        project_members,
    )

    repository = Path(__file__).resolve().parents[5]
    root = (repository / "pyproject.toml").read_bytes()
    projects = {
        name: (repository / "packages" / name / "pyproject.toml").read_bytes()
        for name in project_members(root)
    }
    ownerships(root, projects.__getitem__)
    invalid = (
        (
            "bijux-pollenomics-lra",
            b'[project.entry-points."bijux_pollenomics.extensions"]',
            b"[project.entry-points.other]",
        ),
        (
            "pollenomics",
            b'pollenomics = "pollenomics.cli:main"',
            b'other = "pollenomics.cli:main"',
        ),
        (
            "bijux-pollenomics-dev",
            b"[project.urls]",
            b'[project.scripts]\nbijux-pollenomics-dev = "bijux_pollenomics_dev.cli:main"\n[project.urls]',
        ),
    )
    for name, old, new in invalid:
        changed = dict(projects)
        assert old in changed[name]
        changed[name] = changed[name].replace(old, new)
        with pytest.raises(ValueError):
            ownerships(root, changed.__getitem__)


def test_workspace_roles_refuse_forbidden_declared_dependencies() -> None:
    import pytest

    from bijux_pollenomics.architecture.workspace_metadata import (
        ownerships,
        project_members,
    )

    repository = Path(__file__).resolve().parents[5]
    root = (repository / "pyproject.toml").read_bytes()
    projects = {
        name: (repository / "packages" / name / "pyproject.toml").read_bytes()
        for name in project_members(root)
    }
    ownerships(root, projects.__getitem__)
    for name, dependency in (
        ("bijux-pollenomics", "bijux-pollenomics-dev"),
        ("bijux-pollenomics-lra", "bijux-pollenomics"),
    ):
        changed = dict(projects)
        changed[name] = changed[name].replace(
            b"dependencies = [",
            f'dependencies = ["{dependency}",'.encode(),
            1,
        )
        with pytest.raises(ValueError, match="forbidden workspace dependency"):
            ownerships(root, changed.__getitem__)


def test_engine_responsibility_uses_explicit_architecture_metadata() -> None:
    import pytest

    from bijux_pollenomics.architecture.workspace_metadata import (
        ownerships,
        project_members,
    )

    repository = Path(__file__).resolve().parents[5]
    root = (repository / "pyproject.toml").read_bytes()
    projects = {
        name: (repository / "packages" / name / "pyproject.toml").read_bytes()
        for name in project_members(root)
    }
    engine = "bijux-pollenomics-lra"
    original = ownerships(root, projects.__getitem__)
    changed = dict(projects)
    changed[engine] = changed[engine].replace(
        b"Governed REVEALS and LOVE numerical engine for Bijux Pollenomics.",
        b"Other engine description.",
        1,
    )
    assert ownerships(root, changed.__getitem__) == original
    changed[engine] = changed[engine].replace(
        b"[tool.bijux_pollenomics.architecture]", b"[tool.unrelated.architecture]"
    )
    with pytest.raises(ValueError, match="unexpected workspace ownership metadata"):
        ownerships(root, changed.__getitem__)


def test_workspace_roles_validate_optional_edges() -> None:
    import pytest

    from bijux_pollenomics.architecture.workspace_metadata import (
        ownerships,
        project_members,
    )

    repository = Path(__file__).resolve().parents[5]
    root = (repository / "pyproject.toml").read_bytes()
    projects = {
        name: (repository / "packages" / name / "pyproject.toml").read_bytes()
        for name in project_members(root)
    }
    # The actual host LRA extra is an admitted optional discovery route.
    ownerships(root, projects.__getitem__)
    host = "bijux-pollenomics"
    alternate = dict(projects)
    marker = b"[project.optional-dependencies]\n"
    alternate[host] = alternate[host].replace(
        marker, marker + b'other = ["bijux-pollenomics[lra]"]\n', 1
    )
    ownerships(root, alternate.__getitem__)
    for name, extra in (
        ("bijux-pollenomics", 'forbidden = ["bijux-pollenomics-dev"]'),
        ("bijux-pollenomics-lra", 'forbidden = ["bijux_pollenomics"]'),
        ("pollenomics", 'forbidden = ["bijux-pollenomics-lra"]'),
    ):
        changed = dict(projects)
        marker = b"[project.optional-dependencies]\n"
        assert marker in changed[name]
        changed[name] = changed[name].replace(
            marker, marker + extra.encode() + b"\n", 1
        )
        with pytest.raises(ValueError, match="forbidden optional workspace dependency"):
            ownerships(root, changed.__getitem__)


def test_source_membership_refuses_undeclared_and_symbolic_owners(
    tmp_path: Path,
) -> None:
    import pytest

    from bijux_pollenomics.architecture.workspace_metadata import (
        validate_source_members,
    )

    packages = tmp_path / "packages"
    owner = packages / "known"
    owner.mkdir(parents=True)
    (owner / "pyproject.toml").write_text('[project]\nname = "known"\n')
    extra = packages / "extra"
    extra.mkdir()
    (extra / "pyproject.toml").write_text('[project]\nname = "extra"\n')
    with pytest.raises(ValueError, match="extra"):
        validate_source_members(tmp_path, ("known",))
    (extra / "pyproject.toml").unlink()
    extra.rmdir()
    extra.symlink_to(owner, target_is_directory=True)
    with pytest.raises(ValueError, match="extra"):
        validate_source_members(tmp_path, ("known",))


def test_workspace_snapshot_marker_refuses_invalid_and_ambiguous_states(
    tmp_path: Path,
) -> None:
    import pytest

    from bijux_pollenomics.architecture.workspace_metadata import source_workspace

    package = tmp_path / "packages/bijux-pollenomics"
    package.mkdir(parents=True)
    root_project = tmp_path / "pyproject.toml"
    root_project.write_text(
        '[tool.bijux_pollenomics]\npackages = ["bijux-pollenomics"]\n'
    )
    assert source_workspace(package) == (tmp_path, True)
    snapshot = package / "_workspace"
    snapshot.mkdir()
    with pytest.raises(ValueError):
        source_workspace(package)
    marker = snapshot / "pyproject.toml"
    marker.symlink_to(snapshot / "missing")
    with pytest.raises(ValueError):
        source_workspace(package)
    marker.unlink()
    marker.mkdir()
    with pytest.raises(ValueError):
        source_workspace(package)
    marker.rmdir()
    marker.write_text('[tool.bijux_pollenomics]\npackages = ["bijux-pollenomics"]\n')
    with pytest.raises(ValueError, match="ambiguous"):
        source_workspace(package)
    root_project.write_text("[broken")
    with pytest.raises(ValueError):
        source_workspace(package)
    root_project.unlink()
    root_project.symlink_to(tmp_path / "missing")
    with pytest.raises(ValueError, match="symbolic"):
        source_workspace(package)
    root_project.unlink()
    assert source_workspace(package) == (snapshot, False)


def test_workspace_snapshot_owner_must_be_a_physical_directory(tmp_path: Path) -> None:
    import pytest

    from bijux_pollenomics.architecture.workspace_metadata import source_workspace

    package = tmp_path / "packages/bijux-pollenomics"
    package.mkdir(parents=True)
    marker = package / "_workspace"
    marker.write_text("not a directory")
    with pytest.raises(ValueError, match="directory"):
        source_workspace(package)
    marker.unlink()
    marker.symlink_to(tmp_path / "missing", target_is_directory=True)
    with pytest.raises(ValueError, match="symbolic"):
        source_workspace(package)
