"""Source-bound LandClim panel semantics and numerical refusal checks."""

from __future__ import annotations

from copy import deepcopy
import csv
import io
import json
import os
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics.reporting.context.polygons import build_external_polygon_layer
from bijux_pollenomics.reporting.modeled_context import build_modeled_context_manifest
from bijux_pollenomics_dev.source_completion.landclim_modeled_panels import (
    FIELDS,
    SOURCE,
    _range,
    derive,
)

REPOSITORY = Path(
    os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path(__file__).resolve().parents[4])
)


@pytest.fixture(scope="module")
def source_and_manifest() -> tuple[dict[str, Any], dict[str, Any]]:
    source_path = REPOSITORY / SOURCE
    geojson = json.loads(source_path.read_text())
    layer = build_external_polygon_layer(geojson, source_path=source_path)
    manifest = cast(dict[str, Any], build_modeled_context_manifest([layer]))
    return geojson, manifest


def test_four_source_panels_keep_country_windows_quality_and_uncertainty(
    source_and_manifest: tuple[dict[str, Any], dict[str, Any]],
) -> None:
    geojson, manifest = source_and_manifest
    rows = derive(geojson, manifest)
    assert len(rows) == 400
    assert {row["metric_key"] for row in rows} == {"ET", "ST", "OL", "AL"}
    oldest_denmark = [
        row
        for row in rows
        if row["country"] == "Denmark" and row["source_window"] == "11200-11700 BP"
    ]
    assert len(oldest_denmark) == 4
    assert all(row["cell_count"] == 6 for row in oldest_denmark)
    assert all(row["modeled_count"] == 1 for row in oldest_denmark)
    assert all(row["no_pollen_data_count"] == 5 for row in oldest_denmark)
    assert all(row["minimum_standard_error_percent"] != "" for row in oldest_denmark)
    agricultural = next(row for row in oldest_denmark if row["metric_key"] == "AL")
    assert agricultural["source_class"] == "source_pft_component_of_open_land"
    assert agricultural["source_label"] == "Agricultural land - cereals"
    assert agricultural["minimum_estimate_percent"] == "0"


def test_source_label_drift_is_refused(
    source_and_manifest: tuple[dict[str, Any], dict[str, Any]],
) -> None:
    geojson, manifest = source_and_manifest
    stale = deepcopy(manifest)
    families = stale["metric_families"]
    agricultural = next(
        metric
        for family in families
        if family["key"] == "source_pft_codes"
        for metric in family["metrics"]
        if metric["key"] == "AL"
    )
    agricultural["definition"] = "Measured crop pollen"
    with pytest.raises(ValueError, match="Source metric label changed: AL"):
        derive(geojson, stale)


def test_empty_modeled_group_has_null_numeric_ranges() -> None:
    assert _range([]) == ("", "")


def test_zero_mass_excluded_retains_quality_counts_and_real_ranges(
    source_and_manifest: tuple[dict[str, Any], dict[str, Any]],
) -> None:
    """Five invalid compositions leave range denominators, not source quality."""
    geojson, manifest = source_and_manifest
    baseline = derive(geojson, manifest)
    sensitivity = derive(geojson, manifest, exclude_zero_mass=True)
    old = next(
        r
        for r in baseline
        if r["country"] == "Sweden"
        and r["source_window"] == "350-700 BP"
        and r["metric_key"] == "OL"
    )
    new = next(
        r
        for r in sensitivity
        if r["country"] == "Sweden"
        and r["source_window"] == "350-700 BP"
        and r["metric_key"] == "OL"
    )
    assert (old["modeled_count"], old["minimum_estimate_percent"]) == (26, "0")
    assert (new["modeled_count"], new["invalid_zero_mass_count"]) == (25, 1)
    assert new["minimum_estimate_percent"] == "14.9973251632"
    assert new["minimum_standard_error_percent"] == "1.73658527635"
    assert (
        new["high_quality_count"],
        new["low_quality_count"],
        new["no_pollen_data_count"],
    ) == (
        old["high_quality_count"],
        old["low_quality_count"],
        old["no_pollen_data_count"],
    )
    assert (
        sum(
            cast(int, r["invalid_zero_mass_count"])
            for r in sensitivity
            if r["metric_key"] == "OL"
        )
        == 5
    )
    for previous, current in zip(baseline, sensitivity, strict=True):
        assert (
            cast(int, current["modeled_count"])
            + cast(int, current["no_pollen_data_count"])
            + cast(int, current["invalid_zero_mass_count"])
            == current["cell_count"]
        )
        if current["invalid_zero_mass_count"] == 0:
            assert {
                key: value
                for key, value in current.items()
                if key != "invalid_zero_mass_count"
            } == previous


def test_default_retained_csv_remains_byte_identical(
    source_and_manifest: tuple[dict[str, Any], dict[str, Any]],
) -> None:
    """The historical report stays a separate reproducible product."""
    geojson, manifest = source_and_manifest
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(derive(geojson, manifest))
    historical = (
        REPOSITORY / "docs/report/regions/nordic/landclim-modeled-panels/panels.csv"
    )
    assert stream.getvalue().encode() == historical.read_bytes()


def test_zero_mass_invalid_source_error_is_not_silently_masked(
    source_and_manifest: tuple[dict[str, Any], dict[str, Any]],
) -> None:
    """The existing publication projection refuses inconsistent source errors."""
    geojson, manifest = source_and_manifest
    changed = deepcopy(geojson)
    feature = next(
        f
        for f in changed["features"]
        if f["properties"].get("record_id") == "937075:1336:350-700-bp"
    )
    feature["properties"]["standard_errors"]["OL"] = -1
    with pytest.raises(ValueError, match="invalid OL values"):
        derive(changed, manifest, exclude_zero_mass=True)


def test_sensitivity_rejects_changed_source_pin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Changed source identities are rejected before calculation."""
    from bijux_pollenomics_dev.source_completion import (
        landclim_modeled_panels as panels,
    )

    pins = dict(panels.SENSITIVITY_INPUTS)
    pins[panels.SOURCE] = "0" * 64
    monkeypatch.setattr(panels, "SENSITIVITY_INPUTS", pins)
    with pytest.raises(ValueError, match="source identity changed"):
        panels._sensitivity_inputs(REPOSITORY)


def test_sensitivity_refuses_mutation_after_manifest_validation(
    source_and_manifest: tuple[dict[str, Any], dict[str, Any]],
) -> None:
    """A previously valid manifest cannot authorize changed nonzero rows."""
    geojson, manifest = source_and_manifest
    changed = deepcopy(geojson)
    feature = next(
        f
        for f in changed["features"]
        if f["properties"].get("record_id") == "937075:1030:0-100-bp"
    )
    feature["properties"]["standard_errors"]["OL"] = -1
    with pytest.raises(ValueError):
        derive(changed, manifest, exclude_zero_mass=True)
