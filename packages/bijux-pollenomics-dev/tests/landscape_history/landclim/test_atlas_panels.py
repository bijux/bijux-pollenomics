"""Verify retained source identities and visible review-panel denominators."""

from pathlib import Path
import xml.etree.ElementTree as ET

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.atlas_panels import (
    caption_document,
    figure_bytes,
)
from bijux_pollenomics_dev.landscape_history.landclim.atlas_sources import source_frames


def test_review_panels_are_derived_from_retained_authorities() -> None:
    root = Path(__file__).resolve().parents[5]
    document = caption_document(source_frames(root))
    holdout = document["panels"]["holdout"]
    assert (holdout["site_count"], holdout["sample_count"]) == (3, 228)
    assert (holdout["scored_site_bins"], holdout["attempted_site_bins"]) == (51, 54)
    bands = document["panels"]["landscape"]["bands"]
    assert len(bands) == 5
    assert any(row["status"] == "unavailable" for row in bands)
    assert any(
        float(row["open_land_change_pp"]) > 0
        for row in bands
        if row["open_land_change_pp"] is not None
    )
    svg = ET.fromstring(figure_bytes(document))
    content = " ".join(svg.itertext())
    assert "3 sites" in content and "228 samples" in content and "51 / 54" in content
    assert "Unavailable bands: 1" in content
    assert "unavailable: no fixed-recent cohort" in content
    assert "increase" in content
    high = ET.fromstring(figure_bytes(document, "both_high"))
    high_content = " ".join(high.itertext())
    assert "Both endpoints high quality" in high_content
    assert "Unavailable bands: 2" in high_content
    assert "unavailable: no both-high endpoint cohort" in high_content
    assert "unavailable: no fixed-recent cohort" not in high_content
    assert "-13.26" in high_content and "2 cells" in high_content
    assert high_content != content


def test_stale_cohort_caption_is_refused() -> None:
    root = Path(__file__).resolve().parents[5]
    frames = source_frames(root)
    total = next(
        row
        for row in frames["components"]
        if row["comparison"] == "full"
        and row["cohort"] == "fixed_recent"
        and row["status"] == "available"
    )
    total["ol_change_pp"] = "999"
    with pytest.raises(ValueError, match="caption disagrees"):
        caption_document(frames)
