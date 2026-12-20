"""Keep the release guide aligned with managed configuration and dependencies."""

from __future__ import annotations

import json
from pathlib import Path
import re
import shlex
import subprocess
import tomllib

from packaging.requirements import Requirement
import pytest

REPOSITORY = Path(__file__).resolve().parents[4]
GUIDE = REPOSITORY / "docs/internal/pollenomics-dev/release-support.md"


def _parse_settings(content: str) -> dict[str, str]:
    result = {}
    for line in content.splitlines():
        if not line or line.startswith("#"):
            continue
        key, value = line.split("=", 1)
        tokens = shlex.split(value)
        assert len(tokens) == 1 and key not in result
        result[key] = tokens[0]
    return result


def _settings() -> dict[str, str]:
    return _parse_settings((REPOSITORY / ".github/release.env").read_text())


def _table_distributions(guide: str, surface: str) -> set[str]:
    rows = [line for line in guide.splitlines() if line.startswith(f"| {surface} |")]
    assert len(rows) == 1
    return set(re.findall(r"`([^`]+)`", rows[0]))


def _assert_matrix_matches_guide(guide: str) -> None:
    settings = _settings()
    for surface, key in (
        ("Artifact build", "BIJUX_RELEASE_BUILD_MATRIX_JSON"),
        ("PyPI", "BIJUX_PYPI_PACKAGE_MATRIX_JSON"),
        ("GHCR", "BIJUX_GHCR_RELEASE_PACKAGE_MATRIX_JSON"),
    ):
        rows = json.loads(settings[key])
        slugs = [row["package_slug"] for row in rows]
        assert len(slugs) == len(set(slugs))
        assert _table_distributions(guide, surface) == set(slugs)


def _engine_requirement(requirements: list[str]) -> Requirement:
    matches = [Requirement(item) for item in requirements]
    matches = [item for item in matches if item.name == "bijux-pollenomics-lra"]
    assert len(matches) == 1
    return matches[0]


def test_release_surface_guide_tracks_generated_configuration() -> None:
    guide = GUIDE.read_text(encoding="utf-8")
    _assert_matrix_matches_guide(guide)
    with pytest.raises(AssertionError):
        _assert_matrix_matches_guide(
            guide.replace(
                "| GHCR | `bijux-pollenomics`, `pollenomics` |",
                "| GHCR | `bijux-pollenomics` |",
            )
        )
    command = _settings()["BIJUX_RELEASE_SOURCE_VERIFICATION_COMMAND"]
    assert "bijux-pollenomics-lra" in command
    assert "bijux_pollenomics_dev.ci.lra_reference.release_gate" in command


def test_historical_release_guide_tracks_tagged_configuration() -> None:
    tag = subprocess.run(
        ["git", "rev-parse", "--verify", "refs/tags/v0.1.8^{commit}"],
        cwd=REPOSITORY,
        capture_output=True,
        text=True,
        check=False,
    )
    if tag.returncode:
        pytest.skip("v0.1.8 tag object is unavailable in this checkout")
    tagged = subprocess.run(
        ["git", "show", "v0.1.8:.github/release.env"],
        cwd=REPOSITORY,
        capture_output=True,
        text=True,
        check=True,
    )
    settings = _parse_settings(tagged.stdout)
    guide = GUIDE.read_text(encoding="utf-8")
    for surface, key in (
        ("v0.1.8 artifact build", "BIJUX_RELEASE_BUILD_MATRIX_JSON"),
        ("v0.1.8 PyPI", "BIJUX_PYPI_PACKAGE_MATRIX_JSON"),
        ("v0.1.8 GHCR", "BIJUX_GHCR_RELEASE_PACKAGE_MATRIX_JSON"),
    ):
        slugs = [row["package_slug"] for row in json.loads(settings[key])]
        assert len(slugs) == len(set(slugs))
        assert _table_distributions(guide, surface) == set(slugs)
    assert "BIJUX_RELEASE_SOURCE_VERIFICATION_COMMAND" not in settings


def test_guide_describes_effective_engine_constraints() -> None:
    host = tomllib.loads(
        (REPOSITORY / "packages/bijux-pollenomics/pyproject.toml").read_text()
    )
    developer = tomllib.loads(
        (REPOSITORY / "packages/bijux-pollenomics-dev/pyproject.toml").read_text()
    )
    host_extra = _engine_requirement(host["project"]["optional-dependencies"]["lra"])
    developer_base = _engine_requirement(developer["project"]["dependencies"])
    developer_extra = _engine_requirement(
        developer["project"]["optional-dependencies"]["dev"]
    )
    documented_base = Requirement("bijux-pollenomics-lra>=0.1.5,<0.3")
    documented_extra = Requirement("bijux-pollenomics-lra[dev]>=0.1.5,<1.0")
    assert host_extra.specifier == developer_base.specifier == documented_base.specifier
    assert developer_extra.specifier == documented_extra.specifier
    assert developer_extra.extras == {"dev"}
    for version, expected in (
        ("0.1.5", True),
        ("0.2.9", True),
        ("0.3", False),
        ("1.0", False),
    ):
        assert (
            version in developer_base.specifier and version in developer_extra.specifier
        ) is expected
    guide = GUIDE.read_text(encoding="utf-8")
    assert "`>=0.1.5,<0.3`" in guide and "`>=0.1.5,<1.0`" in guide
