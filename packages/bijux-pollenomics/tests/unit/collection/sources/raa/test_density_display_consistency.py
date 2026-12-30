"""A bound density cell cannot disagree with its displayed count or country."""

from __future__ import annotations

from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.raa import assess_raa_density_authority
from bijux_pollenomics.reporting.context.raa import capture_raa_atlas_input_snapshot
from bijux_pollenomics.reporting.context.raa_staging import stage_raa_publication
from tests.support.context_data.raa import (
    REVIEW_INPUT_PATHS,
    read_json,
    write_authority_fixture,
    write_json,
    write_synthetic_review,
)
from tests.unit.reporting.map_document.browser_semantics.support import (
    run_node_json,
    template_block,
)


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        ("count_label", "999", "density_count_label_mismatch"),
        ("count_label", None, "density_count_label_mismatch"),
        ("country", "Norway", "density_country_mismatch"),
        ("country", None, "density_country_mismatch"),
    ],
)
def test_resealed_inconsistent_cell_is_withheld(
    tmp_path: Path, field: str, value: object, reason: str
) -> None:
    write_authority_fixture(tmp_path)
    path = tmp_path / REVIEW_INPUT_PATHS["normalized_density"]
    density = read_json(path)
    density["features"][0]["properties"][field] = value
    write_json(path, density)
    write_synthetic_review(tmp_path)
    decision = assess_raa_density_authority(tmp_path)
    assert not decision.admitted
    assert reason in decision.reason_codes
    snapshot = capture_raa_atlas_input_snapshot(tmp_path)
    status = snapshot.status()
    publication = status["geometry_publication"]
    assert isinstance(publication, dict)
    assert publication["default_enabled"] is False
    assert publication["status"] == "withheld"
    output = tmp_path / "report"
    output.mkdir()
    with stage_raa_publication(snapshot=snapshot, output_dir=output) as staged:
        staged.validate()
        assert set(staged.expected) == {
            "raa_atlas_input_status.json",
            "publication_manifest.json",
        }
    assert {p.name for p in (output / "context/raa").iterdir()} == set(staged.expected)


def test_valid_cell_and_missing_label_use_consistent_browser_values(
    tmp_path: Path,
) -> None:
    write_authority_fixture(tmp_path)
    path = tmp_path / REVIEW_INPUT_PATHS["normalized_density"]
    density = read_json(path)
    properties = density["features"][0]["properties"]
    assert assess_raa_density_authority(tmp_path).admitted
    assert properties["country"] == "Sweden"
    assert properties["count"] == 1
    assert properties["count_label"] == "1"
    helpers = template_block(
        "function finiteCountValue", "function mappedPointCountLabel"
    )
    polygon = template_block(
        "function polygonFeatureVisible", "function geoJsonPositionIsAdmitted"
    )
    observed = run_node_json(
        "const activeLayerKeys=new Set(['raa']); const activeCountries=new Set(['Sweden']);\n"
        "function modeledContextFeatureVisible(){return true;} function featureInTimeWindow(){return true;}\n"
        + helpers
        + polygon
        + "\nconsole.log(JSON.stringify({display:countDisplayValue(1,'1'), fallback:countDisplayValue(1,null), "
        "visible:polygonFeatureVisible({key:'raa',applies_country_filter:true},{country:'Sweden'}), "
        "foreign:polygonFeatureVisible({key:'raa',applies_country_filter:true},{country:'Norway'})}));"
    )
    assert observed == {
        "display": "1",
        "fallback": "1",
        "visible": True,
        "foreign": False,
    }
    del properties["count_label"]
    write_json(path, density)
    write_synthetic_review(tmp_path)
    assert assess_raa_density_authority(tmp_path).admitted
