"""Bind the reviewed duplicate refusal to retained source bytes."""

from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.country_reports.sweden import (
    metadata,
)


@pytest.mark.parametrize("damage", ["none", "byte", "suffix", "historical", "path"])
def test_source_correspondence_accepts_only_exact_identity_refusal(damage: str) -> None:
    root = next(
        p for p in Path(__file__).parents if (p / "configs/pytest.ini").is_file()
    )
    name = "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/adna/country_outputs/projection/samples.py"
    historical = subprocess.check_output(
        ["git", "-C", str(root), "show", f"5b26e4096:{name}"]
    )
    current = subprocess.check_output(
        ["git", "--no-replace-objects", "-C", str(root), "show", f"2d208e9a5:{name}"]
    )
    if damage == "byte":
        current = current.replace(b"stable token", b"stable TOKEN", 1)
    elif damage == "suffix":
        current += b"# changed\n"
    elif damage == "historical":
        historical += b"# changed\n"
    elif damage == "path":
        name += ".other"
    assert metadata._animal_sample_identity_refusal_matches(
        name, historical, current
    ) is (damage == "none")


def test_later_sample_source_is_not_given_the_reviewed_role() -> None:
    root = next(
        p for p in Path(__file__).parents if (p / "configs/pytest.ini").is_file()
    )
    name = "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/adna/country_outputs/projection/samples.py"
    historical = subprocess.check_output(
        ["git", "--no-replace-objects", "-C", str(root), "show", f"5b26e4096:{name}"]
    )
    later = subprocess.check_output(
        ["git", "--no-replace-objects", "-C", str(root), "show", f"87faf8582:{name}"]
    )
    assert not metadata._animal_sample_identity_refusal_matches(name, historical, later)
