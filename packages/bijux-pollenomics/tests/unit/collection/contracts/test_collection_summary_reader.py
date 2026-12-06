"""Keep the authored collection header tied to the checked-in summary."""

import json
from pathlib import Path


def test_collection_summary_reader_describes_checked_in_header() -> None:
    root = Path(__file__).resolve().parents[6]
    summary = json.loads((root / "data/collection_summary.json").read_bytes())
    page = (
        root / "docs/public/pollenomics-data/publications/collection-summary.md"
    ).read_text()
    header = " ".join(
        page.split("The checked-in summary names", 1)[1].split("\n\n", 1)[0].split()
    )
    assert f"collection version **{summary['version']}**" in header
    assert f"generated on **{summary['generated_on']}**" in header
    labels = {
        "aadr": "AADR",
        "boundaries": "boundaries",
        "landclim": "LandClim",
        "raa": "RAÄ",
        "sead": "SEAD",
        "svar": "SVAR",
    }
    names = [labels.get(name, name.title()) for name in summary["collected_sources"]]
    assert len(names) == 7
    assert (
        f"seven collected families: {', '.join(names[:-1])}, and {names[-1]}." in header
    )
