"""The inherited documentation publication boundary remains effective."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from mkdocs.config import load_config
from mkdocs.structure.files import InclusionLevel, get_files

ROOT = Path(__file__).resolve().parents[4]


def test_publication_exclusions_and_public_material_follow_effective_config() -> None:
    config = load_config(str(ROOT / "mkdocs.yml"))
    files = {entry.src_uri: entry for entry in get_files(config)}
    for name in ("badges.md", "internal/index.md"):
        assert files[name].inclusion in {InclusionLevel.EXCLUDED, InclusionLevel.DRAFT}
    for name in (
        "public/pollenomics/interfaces/cli-surface.md",
        "public/pollenomics/interfaces/atlas-walkthrough.md",
        "assets/bijux_logo.png",
    ):
        assert files[name].inclusion in {
            InclusionLevel.NOT_IN_NAV,
            InclusionLevel.UNDEFINED,
            InclusionLevel.INCLUDED,
        }


def test_walkthrough_has_one_navigation_entry() -> None:
    config = load_config(str(ROOT / "mkdocs.yml"))

    def destinations(value: Any) -> list[str]:
        if isinstance(value, str):
            return [value]
        if isinstance(value, list):
            return [path for item in value for path in destinations(item)]
        if isinstance(value, dict):
            return [path for item in value.values() for path in destinations(item)]
        return []

    assert (
        destinations(config.nav).count(
            "public/pollenomics/interfaces/atlas-walkthrough.md"
        )
        == 1
    )
