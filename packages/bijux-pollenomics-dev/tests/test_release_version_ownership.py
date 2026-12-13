"""Bind release fallback tags to the requested committed project."""

from pathlib import Path
import subprocess
import sys

import pytest

from bijux_pollenomics_dev.release import publication_guard, version_resolver
from bijux_pollenomics_dev.release.publication_guard import assert_publishable_version


def _git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    )


def _repository(root: Path, tag: str) -> Path:
    root.mkdir()
    _git(root, "init", "-q")
    pyproject = root / "pyproject.toml"
    pyproject.write_text(
        '[project]\nname = "example"\ndynamic = ["version"]\n'
        '[tool.hatch.version]\ntag-pattern = "^v(?P<version>.*)$"\n',
        encoding="utf-8",
    )
    _git(root, "add", "pyproject.toml")
    _git(
        root,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "-qm",
        "initial",
    )
    _git(root, "tag", tag)
    return pyproject


def test_fallback_binds_requested_tree_and_exact_revision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = _repository(tmp_path / "first", "v1.2.3")
    second = _repository(tmp_path / "second", "v9.8.7")
    monkeypatch.setattr(version_resolver, "_resolve_hatch_version", lambda _: None)
    monkeypatch.chdir(first.parent)
    assert version_resolver.resolve_version(second, "example") == "9.8.7"
    monkeypatch.chdir(second.parent)
    assert version_resolver.resolve_version(first, "example") == "1.2.3"
    extra = first.parent / "untracked.py"
    extra.write_text("pass\n", encoding="utf-8")
    assert version_resolver.resolve_version(first, "example") == "0.0.0"
    extra.unlink()
    first.write_text(
        first.read_text(encoding="utf-8") + "# changed\n", encoding="utf-8"
    )
    assert version_resolver.resolve_version(first, "example") == "0.0.0"
    _git(first.parent, "add", "pyproject.toml")
    _git(
        first.parent,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "-qm",
        "later",
    )
    assert version_resolver.resolve_version(first, "example") == "0.0.0"
    unowned = tmp_path / "pyproject.toml"
    unowned.write_text(second.read_text(encoding="utf-8"), encoding="utf-8")
    assert version_resolver.resolve_version(unowned, "example") == "0.0.0"


def test_fallback_rejects_ambiguous_and_invalid_exact_tags(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = _repository(tmp_path / "repo", "v1.2.3")
    monkeypatch.setattr(version_resolver, "_resolve_hatch_version", lambda _: None)
    _git(project.parent, "tag", "v2.0.0")
    with pytest.raises(ValueError, match="multiple distinct"):
        version_resolver.resolve_version(project, "example")
    _git(project.parent, "tag", "-d", "v2.0.0")
    _git(project.parent, "tag", "vnot-a-version")
    with pytest.raises(ValueError, match="invalid version tag"):
        version_resolver.resolve_version(project, "example")


def test_publication_guard_refuses_unresolved_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = _repository(tmp_path / "repo", "v1.2.3")
    _git(project.parent, "tag", "-d", "v1.2.3")
    monkeypatch.setattr(version_resolver, "_resolve_hatch_version", lambda _: None)
    monkeypatch.setattr(
        sys,
        "argv",
        ["publication_guard", "--pyproject", str(project), "--package-name", "example"],
    )
    with pytest.raises(SystemExit, match="unable to resolve package version"):
        publication_guard.main()


def test_fallback_normalizes_a_tag_and_rejects_untracked_nested_project(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = _repository(tmp_path / "repo", "v1.2RC1")
    monkeypatch.setattr(version_resolver, "_resolve_hatch_version", lambda _: None)
    assert version_resolver.resolve_version(project, "example") == "1.2rc1"
    nested = project.parent / "untracked" / "pyproject.toml"
    nested.parent.mkdir()
    nested.write_text(project.read_text(encoding="utf-8"), encoding="utf-8")
    assert version_resolver.resolve_version(nested, "example") == "0.0.0"


@pytest.mark.parametrize("version", ["1.2.3rc1", "1.2.3.dev1", "1.2.3a1", "1.2.3b1"])
def test_prereleases_use_pep440_semantics(version: str) -> None:
    with pytest.raises(ValueError, match="prerelease"):
        assert_publishable_version(version)
    assert_publishable_version(version, allow_prerelease=True)


def test_local_version_is_not_misclassified_as_prerelease() -> None:
    assert_publishable_version("1.2.3+abc", allow_local_version=True)
    with pytest.raises(ValueError, match="local build marker"):
        assert_publishable_version("1.2.3+abc")
    with pytest.raises(ValueError, match="invalid package version"):
        assert_publishable_version(
            "banana", allow_prerelease=True, allow_local_version=True
        )
