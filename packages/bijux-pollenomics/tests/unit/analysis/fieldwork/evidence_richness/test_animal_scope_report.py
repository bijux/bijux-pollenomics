"""Selected animal reports stay separate from published legacy reports."""

from __future__ import annotations

from dataclasses import replace
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from bijux_pollenomics.analysis.fieldwork.evidence_richness.service import (
    animal_scope_report,
)
from bijux_pollenomics.analysis.fieldwork.evidence_richness.service.animal_scope_report import (
    build_selected_animal_scope_report,
)
from bijux_pollenomics.analysis.fieldwork.evidence_richness.service.orchestration import (
    build_sweden_lake_evidence_richness_report,
)
from bijux_pollenomics.analysis.review.fieldwork.lake_evidence_richness_packets.csv_exports import (
    write_lake_evidence_richness_band_csv,
    write_lake_evidence_richness_registry_csv,
    write_lake_evidence_richness_scenario_csv,
)
from bijux_pollenomics.analysis.review.fieldwork.lake_evidence_richness_packets.payloads import (
    write_lake_evidence_richness_geojson,
    write_lake_evidence_richness_json,
)
from bijux_pollenomics.analysis.review.fieldwork.lake_evidence_richness_packets.publication import (
    write_lake_evidence_richness_map_html,
)
from bijux_pollenomics.analysis.review.fieldwork.lake_fieldwork_preparation_packets.csv_output import (
    write_csv,
)
from bijux_pollenomics.analysis.review.fieldwork.lake_fieldwork_preparation_packets.json_output import (
    write_json,
)
from bijux_pollenomics.analysis.review.fieldwork.lake_fieldwork_preparation_packets.operations_api import (
    write_lake_fieldwork_preparation_csv,
    write_lake_fieldwork_preparation_json,
)

from ..lake_fieldwork_preparation.support import _report
from .test_animal_scope_sensitivity import _bundle, _inventory


def test_selected_report_is_not_a_legacy_report(tmp_path: Path) -> None:
    root = Path(os.environ.get("BIJUX_TEST_DATA_ROOT", "data"))
    result = build_selected_animal_scope_report(
        context_root=tmp_path,
        source_data_root=root,
        animal_bundle=_bundle(),
        point_input_inventory=_inventory(root),
        human_localities=(),
    )
    assert result.scope_counts["domesticated_core"]["samples"] == 3
    assert result.scope_counts["wild_or_progenitor_context"]["samples"] == 2
    account = result.atlas_locality_accounting
    assert (
        account["posture"] == "selected_atlas_first_decision_not_scientific_admission"
    )
    assert account["locality_occurrences"] == 549
    assert account["atlas_emitted_rows"] == 167
    assert account["projection_country"] == "Sweden"
    assert account["country_projected_rows"] == 3
    assert account["not_projected_to_country_rows"] == 164
    assert sum(account["first_decision_counts"].values()) == 549
    assert (
        result.source_inventory["posture"]
        == "caller_declared_selected_point_inputs_only"
    )
    assert result.report_schema == "sweden-lake-evidence-richness-selected-animal.v1"
    assert not hasattr(result, "assessments")
    with pytest.raises(AttributeError):
        result.as_dict()  # type: ignore[attr-defined]
    for writer in (
        write_lake_evidence_richness_json,
        write_lake_evidence_richness_geojson,
        write_lake_evidence_richness_band_csv,
        write_lake_evidence_richness_registry_csv,
        write_lake_evidence_richness_scenario_csv,
        write_lake_fieldwork_preparation_json,
        write_lake_fieldwork_preparation_csv,
    ):
        path = tmp_path / "published.json"
        path.write_text("previous report")
        with pytest.raises(TypeError):
            writer(path, cast(Any, result))
        assert path.read_text() == "previous report"
    with pytest.raises(TypeError):
        write_lake_evidence_richness_map_html(
            path, cast(Any, result), version="test", generated_on="1970-01-01"
        )
    assert path.read_text() == "previous report"
    assert not (tmp_path / "_map_assets").exists()
    for low_writer in (write_csv, write_json):
        with pytest.raises(TypeError):
            low_writer(
                path, cast(Any, result), top_n=20, build_payload=lambda *_a, **_k: {}
            )
        assert path.read_text() == "previous report"
    assets = tmp_path / "_map_assets"
    assets.mkdir()
    (assets / "sentinel").write_text("previous assets")
    with pytest.raises(TypeError):
        write_lake_evidence_richness_map_html(
            path, cast(Any, result), version="test", generated_on="1970-01-01"
        )
    assert (assets / "sentinel").read_text() == "previous assets"
    assert list(assets.iterdir()) == [assets / "sentinel"]


def test_unsupported_report_schema_is_refused_before_csv_write(tmp_path: Path) -> None:
    path = tmp_path / "published.csv"
    path.write_text("previous report")
    report = replace(_report(), schema_version="unrecognized")
    with pytest.raises(ValueError, match="v3"):
        write_lake_evidence_richness_scenario_csv(path, report)
    assert path.read_text() == "previous report"


def test_report_receives_only_owned_domestic_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = Path(os.environ.get("BIJUX_TEST_DATA_ROOT", "data"))
    seen: list[dict[str, object]] = []

    def capture(**kwargs: object) -> SimpleNamespace:
        rows = kwargs["animal_localities"]
        assert isinstance(rows, tuple)
        seen.extend(rows)
        return SimpleNamespace(
            assessments=(), methodology={}, radii_km=(20,), candidate_count=0
        )

    monkeypatch.setattr(
        animal_scope_report, "build_sweden_lake_evidence_richness_report", capture
    )
    build_selected_animal_scope_report(
        context_root=tmp_path,
        source_data_root=root,
        animal_bundle=_bundle(),
        point_input_inventory=_inventory(root),
        human_localities=(),
    )
    assert len(seen) == 1
    assert seen[0]["animal_scope"] == "domesticated_core"
    assert len(seen[0]["sample_ids"]) == 3  # type: ignore[arg-type]


def test_foreign_country_is_refused(tmp_path: Path) -> None:
    root = Path(os.environ.get("BIJUX_TEST_DATA_ROOT", "data"))
    with pytest.raises(ValueError, match="Sweden"):
        build_selected_animal_scope_report(
            context_root=tmp_path,
            source_data_root=root,
            animal_bundle=replace(_bundle(), country="Denmark"),
            point_input_inventory=_inventory(root),
            human_localities=(),
        )


@pytest.mark.parametrize("radii", [(20.9,), (True,), (20, 20), (20, 10), (), (15,)])
def test_selected_report_refuses_unqualified_radii(
    tmp_path: Path, radii: tuple[object, ...]
) -> None:
    root = Path(os.environ.get("BIJUX_TEST_DATA_ROOT", "data"))
    with pytest.raises(ValueError):
        build_selected_animal_scope_report(
            context_root=tmp_path,
            source_data_root=root,
            animal_bundle=_bundle(),
            point_input_inventory=_inventory(root),
            human_localities=(),
            radii_km=cast(Any, radii),
        )


def test_valid_selected_radii_and_legacy_normalization(tmp_path: Path) -> None:
    root = Path(os.environ.get("BIJUX_TEST_DATA_ROOT", "data"))
    selected = build_selected_animal_scope_report(
        context_root=tmp_path,
        source_data_root=root,
        animal_bundle=_bundle(),
        point_input_inventory=_inventory(root),
        human_localities=(),
        radii_km=(10, 20),
    )
    assert selected.radii_km == (10, 20)
    legacy = build_sweden_lake_evidence_richness_report(
        context_root=tmp_path,
        human_localities=(),
        animal_localities=(),
        radii_km=cast(Any, (20.9, True, 20)),
    )
    assert legacy.radii_km == (1, 20)
