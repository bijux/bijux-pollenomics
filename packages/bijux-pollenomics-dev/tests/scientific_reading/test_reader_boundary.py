"""Reader files and search postings are both checked before publication."""

from __future__ import annotations

import json
from pathlib import Path
import runpy

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]
WALKTHROUGH = "public/pollenomics/interfaces/atlas-walkthrough/"
PEAK_RENDERER = "public/pollenomics/science/landclim-peak-openness/render.py"


@pytest.fixture
def site(tmp_path: Path) -> Path:
    for path in (
        WALKTHROUGH + "index.html",
        "public/pollenomics/interfaces/cli-surface/index.html",
        "assets/javascripts/mermaid-init.js",
    ):
        asset = tmp_path / path
        asset.parent.mkdir(parents=True, exist_ok=True)
        asset.write_text("fixture", encoding="utf-8")
    _write_index(tmp_path, [WALKTHROUGH])
    return tmp_path


def _write_index(site: Path, locations: list[str]) -> None:
    index = site / "search/search_index.json"
    index.parent.mkdir(exist_ok=True)
    index.write_text(
        json.dumps({"docs": [{"location": location} for location in locations]}),
        encoding="utf-8",
    )


def _verify(site: Path) -> None:
    module = runpy.run_path(
        str(REPO_ROOT / "configs/docs/publication/reader_boundary.py")
    )
    module["verify_reader_boundary"](site)


def test_retained_reader_files_and_search_posting_pass(site: Path) -> None:
    _verify(site)


@pytest.mark.parametrize(
    "path", ["badges/index.html", "internal/article/index.html", PEAK_RENDERER]
)
def test_excluded_rendered_path_is_refused(site: Path, path: str) -> None:
    unwanted = site / path
    unwanted.parent.mkdir(parents=True)
    unwanted.write_text("fixture", encoding="utf-8")
    with pytest.raises(ValueError, match="Excluded reader paths were built"):
        _verify(site)


@pytest.mark.parametrize(
    "route", ["badges/#badge", "internal/article/", "internal%2F", PEAK_RENDERER]
)
def test_excluded_search_posting_is_refused(site: Path, route: str) -> None:
    _write_index(site, [WALKTHROUGH, route])
    with pytest.raises(ValueError, match="Excluded reader paths were indexed"):
        _verify(site)


def test_missing_public_walkthrough_posting_is_refused(site: Path) -> None:
    _write_index(site, ["public/pollenomics/interfaces/cli-surface/"])
    with pytest.raises(ValueError, match="walkthrough is missing"):
        _verify(site)
