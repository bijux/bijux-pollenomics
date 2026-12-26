from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
import hashlib
import json
from pathlib import Path

import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.inputs.validation import validate_request
from bijux_pollenomics.analysis.lra.materialization.requests import (
    project_synthetic_neotoma_request,
)

from .fixture import projection_fixture


@contextmanager
def _refuses(reasons: str) -> Iterator[None]:
    with pytest.raises(LRARefusal) as raised:
        yield
    assert raised.value.reason_code in reasons.split("|")


def test_source_cells_zero_and_chronology_are_bound_into_portable_request(
    tmp_path: Path,
) -> None:
    inputs = projection_fixture(tmp_path)
    result = project_synthetic_neotoma_request(**inputs)
    request = json.loads((result.output_directory / "request.json").read_bytes())
    assert result.selected_samples == 2
    assert result.selected_cells == 4
    assert request["regional"]["samples"][0]["counts"] == [0, 100]
    assert request["local"]["samples"][0]["counts"] == [70, 30]
    assert request["regional"]["samples"][0]["age_support_bp"] == [[5400, 5600]]
    assert request["regional"]["samples"][0]["age_type"] == "calendar_bp"
    assert len(request["exclusions"]) == 7
    assert (
        validate_request(request, input_root=result.output_directory).sha256
        == result.request_sha256
    )
    manifest = json.loads((result.output_directory / "manifest.json").read_bytes())
    for item in manifest["artifacts"]:
        content = (result.output_directory / item["path"]).read_bytes()
        assert len(content) == item["size_bytes"]
        assert hashlib.sha256(content).hexdigest() == item["sha256"]
    lineage = json.loads((result.output_directory / "lineage.json").read_bytes())
    assert lineage["available_samples"] == 9
    assert lineage["available_observations"] == 18
    assert len(lineage["cells"]) == 4
    assert manifest["empirical_validation_status"] == "not_evaluated"
    inputs["output_directory"] = tmp_path / "repeated"
    repeated = project_synthetic_neotoma_request(**inputs)
    assert repeated.manifest_sha256 == result.manifest_sha256


@pytest.mark.parametrize(
    "source_options", [{"synthetic": False}, {"omitted_marker_part": 9}]
)
def test_template_cannot_relabel_real_or_partially_marked_source(
    tmp_path: Path, source_options: dict[str, object]
) -> None:
    inputs = projection_fixture(tmp_path, **source_options)
    assert inputs["request_template"]["data_kind"] == "synthetic"
    with _refuses("synthetic_source_origin_required"):
        project_synthetic_neotoma_request(**inputs)
    assert not inputs["output_directory"].exists()


@pytest.mark.parametrize("value", [None, True, -1, 0.5, 9007199254740993])
def test_invalid_count_is_never_filled_or_rounded(
    tmp_path: Path, value: object
) -> None:
    inputs = projection_fixture(tmp_path, first_value=value)
    with _refuses("source_cell_not_count|invalid_count_denominator"):
        project_synthetic_neotoma_request(**inputs)
    assert not inputs["output_directory"].exists()


def test_mixed_native_count_units_require_explicit_transform(tmp_path: Path) -> None:
    inputs = projection_fixture(tmp_path, unit="number")
    with _refuses("incompatible_source_count_units"):
        project_synthetic_neotoma_request(**inputs)


def test_radiocarbon_claim_never_becomes_calendar_age(tmp_path: Path) -> None:
    inputs = projection_fixture(tmp_path, age_type="Radiocarbon years BP")
    with _refuses("source_chronology_not_comparable"):
        project_synthetic_neotoma_request(**inputs)


@pytest.mark.parametrize("mutation", ["missing", "duplicate", "reused", "wrong_owner"])
def test_cell_inventory_requires_exact_source_ownership(
    tmp_path: Path, mutation: str
) -> None:
    inputs = projection_fixture(tmp_path)
    cells = inputs["cell_bindings"]
    if mutation == "missing":
        cells.pop()
    elif mutation == "duplicate":
        cells.append(cells[0])
    elif mutation == "reused":
        cells[1] = replace(cells[1], observation_id=cells[0].observation_id)
    else:
        cells[0], cells[2] = (
            replace(cells[0], observation_id=cells[2].observation_id),
            replace(cells[2], observation_id=cells[0].observation_id),
        )
    with _refuses("source_cell_inventory_mismatch|source_cell_identity_mismatch"):
        project_synthetic_neotoma_request(**inputs)


def test_foreign_sample_chronology_binding_refuses(tmp_path: Path) -> None:
    inputs = projection_fixture(tmp_path)
    claims = inputs["chronology_bindings"]
    claims[0] = replace(claims[0], chronology_claim_id=claims[1].chronology_claim_id)
    with _refuses("chronology_sample_ownership_mismatch"):
        project_synthetic_neotoma_request(**inputs)


def test_prefilled_counts_and_unaccounted_samples_refuse(tmp_path: Path) -> None:
    inputs = projection_fixture(tmp_path)
    request = inputs["request_template"]
    request["regional"]["samples"][0]["counts"] = [1, 2]
    with _refuses("prefilled_derived_source_field"):
        project_synthetic_neotoma_request(**inputs)
    del request["regional"]["samples"][0]["counts"]
    request["exclusions"].pop()
    with _refuses("source_sample_denominator_mismatch"):
        project_synthetic_neotoma_request(**inputs)


def test_parameter_evidence_must_match_actual_parameter_values(tmp_path: Path) -> None:
    inputs = projection_fixture(tmp_path)
    inputs["request_template"]["parameters"][0]["ppe"] = 9
    with _refuses("fixture_declaration_mismatch"):
        project_synthetic_neotoma_request(**inputs)


def test_output_overlap_and_foreign_destination_refuse_before_writes(
    tmp_path: Path,
) -> None:
    inputs = projection_fixture(tmp_path)
    inputs["output_directory"] = inputs["raw_root"] / "bridge" / ".." / "nested"
    with pytest.raises(ValueError, match="overlap"):
        project_synthetic_neotoma_request(**inputs)
    assert not (inputs["raw_root"] / "nested").exists()
    output = tmp_path / "foreign"
    output.mkdir()
    (output / "keep").write_text("foreign")
    inputs["output_directory"] = output
    with pytest.raises(FileExistsError):
        project_synthetic_neotoma_request(**inputs)
    assert (output / "keep").read_text() == "foreign"


@pytest.mark.parametrize(
    ("element", "element_type"),
    [
        (None, "pollen"),
        ("", "pollen"),
        ("seed", "pollen"),
        ("pollen", None),
        ("seed", "seed"),
        ("pollen", "Pollen"),
    ],
)
def test_raw_source_element_labels_refuse_before_request_publication(
    tmp_path: Path, element: object, element_type: object
) -> None:
    inputs = projection_fixture(
        tmp_path,
        first_value=60,
        source_element=element,
        source_element_type=element_type,
    )
    raw_part = inputs["raw_root"] / "part-001.json"
    original = raw_part.read_bytes()
    datum = json.loads(original)["rows"][0]["site"]["collectionunit"]["dataset"][
        "samples"
    ][0]["datum"][0]
    assert datum["element"] == element
    assert datum["elementtype"] == element_type
    with _refuses("source_cell_identity_mismatch"):
        project_synthetic_neotoma_request(**inputs)
    assert not inputs["output_directory"].exists()
    assert raw_part.read_bytes() == original
    assert "counts" not in inputs["request_template"]["regional"]["samples"][0]


@pytest.mark.parametrize("element", ["pollen", "POLLEN"])
def test_consistent_raw_pollen_labels_preserve_selected_count_denominators(
    tmp_path: Path, element: str
) -> None:
    inputs = projection_fixture(tmp_path, first_value=60, source_element=element)
    result = project_synthetic_neotoma_request(**inputs)
    request = json.loads((result.output_directory / "request.json").read_bytes())
    assert result.selected_samples == 2
    assert result.selected_cells == 4
    assert request["regional"]["samples"][0]["counts"] == [60, 100]
    assert request["local"]["samples"][0]["counts"] == [70, 30]
    assert len(request["exclusions"]) == 7
    assert (
        validate_request(request, input_root=result.output_directory).sha256
        == result.request_sha256
    )


def test_request_bound_owner_and_expected_source_roster(tmp_path: Path) -> None:
    inputs = projection_fixture(tmp_path, selected_owner_site=1)
    inputs["cell_bindings"].reverse()
    inputs["chronology_bindings"].reverse()
    result = project_synthetic_neotoma_request(**inputs)
    request = json.loads((result.output_directory / "request.json").read_bytes())
    assert [
        (
            role,
            request[role]["samples"][0]["sample_id"],
            request[role]["samples"][0]["counts"],
        )
        for role in ("regional", "local")
    ] == [
        ("regional", "neotoma:sample:100", [0, 100]),
        ("local", "neotoma:sample:200", [70, 30]),
    ]


def test_request_bound_quarantined_owner_cannot_enter_request(tmp_path: Path) -> None:
    inputs = projection_fixture(tmp_path, selected_owner_site=999)
    with _refuses("source_cell_not_count"):
        project_synthetic_neotoma_request(**inputs)
    assert not inputs["output_directory"].exists()


def test_request_bound_missing_value_is_not_observed_zero(tmp_path: Path) -> None:
    inputs = projection_fixture(tmp_path, selected_owner_site=1, omit_first_value=True)
    with _refuses("source_cell_not_count|invalid_count_denominator"):
        project_synthetic_neotoma_request(**inputs)
    assert not inputs["output_directory"].exists()


def test_request_bound_repeated_sample_with_changed_parent_refuses(
    tmp_path: Path,
) -> None:
    with pytest.raises(ValueError, match="contradicts parent"):
        projection_fixture(tmp_path, selected_owner_site=1, repeated_sample=True)
    assert not (tmp_path / "projection").exists()


@pytest.mark.parametrize("mutation", ["reused", "wrong_owner"])
def test_request_bound_occurrence_cannot_be_reused_or_reparented(
    tmp_path: Path, mutation: str
) -> None:
    inputs = projection_fixture(tmp_path, selected_owner_site=1)
    cells = inputs["cell_bindings"]
    if mutation == "reused":
        cells[1] = replace(cells[1], observation_id=cells[0].observation_id)
    else:
        cells[0], cells[2] = (
            replace(cells[0], observation_id=cells[2].observation_id),
            replace(cells[2], observation_id=cells[0].observation_id),
        )
    with _refuses("source_cell_inventory_mismatch|source_cell_identity_mismatch"):
        project_synthetic_neotoma_request(**inputs)
    assert not inputs["output_directory"].exists()


@pytest.mark.parametrize("scenario", ["accepted", "omitted", "quarantined"])
@pytest.mark.parametrize("reverse", [False, True])
def test_compact_bound_source_roster_drives_synthetic_request(
    tmp_path: Path, scenario: str, reverse: bool
) -> None:
    from bijux_pollenomics.analysis.lra.materialization.requests import (
        SourceCellBinding,
    )
    from bijux_pollenomics.collection.sources.neotoma import (
        read_compact_source_evidence,
    )
    from bijux_pollenomics.collection.sources.neotoma.client import (
        neotoma_download_dataset_id,
    )
    from bijux_pollenomics.collection.sources.neotoma.compact_source import (
        COMPACT_INVENTORY_SCHEMA,
        compact_source_binding,
    )
    from bijux_pollenomics.collection.sources.neotoma.production import (
        load_validated_neotoma_raw_archive,
    )
    from bijux_pollenomics.collection.sources.neotoma.site_inventory import (
        build_neotoma_site_rows_from_downloads,
        build_neotoma_site_snapshot_rows,
    )
    from bijux_pollenomics.collection.sources.neotoma.source_ownership.receipt import (
        capture_marked_archive_dispositions,
    )

    inputs = projection_fixture(
        tmp_path,
        selected_owner_site=999 if scenario == "quarantined" else 1,
        omit_first_value=scenario == "omitted",
    )
    raw = inputs["raw_root"]
    rows, source_id = load_validated_neotoma_raw_archive(raw)
    receipt, _ = capture_marked_archive_dispositions(raw, rows)
    assert receipt is not None
    accepted = {
        row["dataset_id"]
        for row in receipt["dispositions"]
        if row["status"] == "accepted"
    }
    accepted_rows = [
        row
        for row in rows
        if neotoma_download_dataset_id(row, clean_optional_text_fn=str) in accepted
    ]
    compact_rows = build_neotoma_site_snapshot_rows(
        build_neotoma_site_rows_from_downloads(accepted_rows)
    )
    compact_path = tmp_path / "compact.json"
    compact_path.write_text(
        json.dumps(
            {
                "schema_version": COMPACT_INVENTORY_SCHEMA,
                "source_authority": compact_source_binding(source_id),
                "site_count": len(compact_rows),
                "dataset_count": len(accepted_rows),
                "rows": compact_rows,
            }
        )
    )
    detail = read_compact_source_evidence(compact_path, raw, inputs["normalized_root"])
    roles = {"neotoma:sample:100": "regional", "neotoma:sample:200": "local"}
    observations = [
        row.payload()
        for row in detail.rows("observations")
        if row.payload()["sample_id"] in roles
    ]
    actual = sorted(
        (
            row["sample_id"],
            row["source_reported_name"],
            "value" in row["source_payload"],
            row["source_payload"].get("value"),
        )
        for row in observations
    )
    expected = [
        (
            "neotoma:sample:100",
            "Alnus",
            scenario != "omitted",
            None if scenario == "omitted" else 0,
        ),
        ("neotoma:sample:100", "Betula", True, 100),
        ("neotoma:sample:200", "Alnus", True, 70),
        ("neotoma:sample:200", "Betula", True, 30),
    ]
    if scenario == "quarantined":
        expected = expected[2:]
    assert actual == expected
    inputs["cell_bindings"] = [
        SourceCellBinding(
            roles[row["sample_id"]],
            row["sample_id"],
            row["source_reported_name"],
            row["observation_id"],
        )
        for row in observations
    ]
    if reverse:
        inputs["cell_bindings"].reverse()
        inputs["chronology_bindings"].reverse()
    if scenario != "accepted":
        with _refuses(
            "source_cell_inventory_mismatch|source_cell_not_count|invalid_count_denominator"
        ):
            project_synthetic_neotoma_request(**inputs)
        assert not inputs["output_directory"].exists()
        return
    result = project_synthetic_neotoma_request(**inputs)
    request = json.loads((result.output_directory / "request.json").read_bytes())
    assert request["regional"]["samples"][0]["counts"] == [0, 100]
    assert request["local"]["samples"][0]["counts"] == [70, 30]
