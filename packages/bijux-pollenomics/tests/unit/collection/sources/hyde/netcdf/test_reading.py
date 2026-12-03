from __future__ import annotations

from collections.abc import Callable
import inspect
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.collection.sources.hyde.netcdf import (
    HydeNetcdfDeclarationInventory,
    read_hyde_netcdf_declaration_inventory,
    reopen_hyde_netcdf_declaration_inventory,
)
from bijux_pollenomics.collection.sources.hyde.netcdf.reading import (
    _read_hyde_netcdf_declaration_inventory,
    _reopen_hyde_netcdf_declaration_inventory,
)
from bijux_pollenomics.collection.sources.quarantine import IntakeRefusal

from .support import rewrite_headers, rewrite_json, write_inputs


def _read(inputs: dict[str, object]) -> object:
    return _read_hyde_netcdf_declaration_inventory(**inputs)  # type: ignore[arg-type]


def test_v2_mention_review_is_preserved_without_migrating_v1(tmp_path: Path) -> None:
    inputs = write_inputs(tmp_path)
    legacy = _read_hyde_netcdf_declaration_inventory(**inputs)  # type: ignore[arg-type]
    assert "license_mention_requires_review" not in legacy.conflicts

    def upgrade(value: dict[str, Any]) -> None:
        value["schema_version"] = "hyde-native-metadata-review.v2"
        value["conflicts"].append("license_mention_requires_review")
        value["claims"].extend(
            [
                {
                    "topic": "license_mention",
                    "source": "provider_license",
                    "value": "Attribution-NonCommercial 4.0 International",
                    "context": "literal substring; not a license determination",
                },
                {
                    "topic": "license_mention",
                    "source": "provider_readme",
                    "value": "CC BY 3.0",
                    "context": "literal substring; not a license determination",
                },
                {
                    "topic": "license",
                    "source": "provider_yoda",
                    "value": "different license text",
                    "context": "License",
                },
            ]
        )

    rewrite_json(inputs, "conflict_report", upgrade)
    updated = _read_hyde_netcdf_declaration_inventory(**inputs)  # type: ignore[arg-type]
    assert set(updated.conflicts) == set(legacy.conflicts) | {
        "license_mention_requires_review"
    }
    assert updated.publication_allowed is False and updated.rights_cleared is False

    def equate_declarations(value: dict[str, Any]) -> None:
        header = next(
            row
            for row in value["claims"]
            if row["source"] == "netcdf_headers" and row["topic"] == "license"
        )
        yoda = next(
            row
            for row in value["claims"]
            if row["source"] == "provider_yoda" and row["topic"] == "license"
        )
        yoda["value"] = header["value"]

    rewrite_json(inputs, "conflict_report", equate_declarations)
    with pytest.raises(IntakeRefusal, match="hyde_netcdf_conflicts_invalid"):
        _read(inputs)

    def restore_declaration(value: dict[str, Any]) -> None:
        yoda = next(
            row
            for row in value["claims"]
            if row["source"] == "provider_yoda" and row["topic"] == "license"
        )
        yoda["value"] = "different license text"

    rewrite_json(inputs, "conflict_report", restore_declaration)

    def remove_mention(value: dict[str, Any]) -> None:
        value["claims"] = [
            claim for claim in value["claims"] if claim["source"] != "provider_readme"
        ]

    rewrite_json(inputs, "conflict_report", remove_mention)
    with pytest.raises(IntakeRefusal, match="hyde_netcdf_license_mentions_invalid"):
        _read(inputs)


@pytest.mark.parametrize("schema", ["v1", "v2"])
def test_wrong_versioned_conflict_set_is_refused(tmp_path: Path, schema: str) -> None:
    inputs = write_inputs(tmp_path)

    def alter(value: dict[str, Any]) -> None:
        value["schema_version"] = f"hyde-native-metadata-review.{schema}"
        if schema == "v1":
            value["conflicts"].append("license_mention_requires_review")

    rewrite_json(inputs, "conflict_report", alter)
    with pytest.raises(IntakeRefusal, match="hyde_netcdf_conflicts_invalid"):
        _read(inputs)


def test_retains_exact_declaration_closure_without_admission(tmp_path: Path) -> None:
    product = _read_hyde_netcdf_declaration_inventory(
        **write_inputs(tmp_path)  # type: ignore[arg-type]
    )
    assert len(product.files) == 48
    assert product.scenario_counts == (("base", 16), ("lower", 16), ("upper", 16))
    assert [axis.name for axis in product.axes] == ["time", "lat", "lon"]
    assert product.axes[0].coordinate_values == (-365.0, 0.0, 365.0)
    assert product.axes[0].spacing == (365.0, 365.0)
    assert product.axes[1].orientation == "descending"
    assert product.axes[2].orientation == "ascending"
    assert product.files[0].dimensions == ("time", "lat", "lon")
    assert product.files[0].fill_value == -9999.0
    assert product.native_release_admitted is False
    assert product.rights_cleared is False
    assert product.crs_assigned is False
    assert product.canonical_bp_conversion_allowed is False
    assert product.scenario_confidence_bounds is False
    assert product.publication_allowed is False
    assert product.independent_measured_vegetation_truth is False
    assert product.scientific_acceptance == "not_evaluated"
    assert len(product.sha256) == 64
    assert product.payload()["schema_version"] == "hyde-netcdf-declaration-inventory.v1"


def test_public_reader_embeds_the_shipped_parent_identities() -> None:
    assert tuple(
        inspect.signature(read_hyde_netcdf_declaration_inventory).parameters
    ) == (
        "file_inventory_path",
        "inventory_report_path",
        "header_inventory_path",
        "conflict_report_path",
    )
    assert tuple(
        inspect.signature(reopen_hyde_netcdf_declaration_inventory).parameters
    ) == (
        "canonical_bytes",
        "file_inventory_path",
        "inventory_report_path",
        "header_inventory_path",
        "conflict_report_path",
    )


def test_typed_reopen_is_bound_to_the_same_authenticated_parents(
    tmp_path: Path,
) -> None:
    class BytesSubclass(bytes):
        pass

    inputs = write_inputs(tmp_path)
    product = _read_hyde_netcdf_declaration_inventory(
        **inputs  # type: ignore[arg-type]
    )
    reopened = _reopen_hyde_netcdf_declaration_inventory(
        product.canonical_bytes,
        **inputs,  # type: ignore[arg-type]
    )
    assert reopened == product
    with pytest.raises(IntakeRefusal, match="hyde_netcdf_canonical_identity_invalid"):
        _reopen_hyde_netcdf_declaration_inventory(
            product.canonical_bytes + b"\n",
            **inputs,  # type: ignore[arg-type]
        )
    with pytest.raises(IntakeRefusal, match="hyde_netcdf_canonical_identity_invalid"):
        _reopen_hyde_netcdf_declaration_inventory(
            BytesSubclass(product.canonical_bytes),
            **inputs,  # type: ignore[arg-type]
        )


def _wrong_file_identity(rows: list[dict[str, Any]]) -> None:
    rows[0]["bytes"] += 1


def _wrong_dimension(rows: list[dict[str, Any]]) -> None:
    rows[0]["dimensions"]["lat"]["size"] += 1


def _wrong_data_order(rows: list[dict[str, Any]]) -> None:
    variable = Path(rows[0]["path"]).stem
    rows[0]["variables"][variable]["dimensions"] = ["time", "lon", "lat"]


def _wrong_axis_order(rows: list[dict[str, Any]]) -> None:
    rows[0]["variables"]["lat"]["coordinate_values"].reverse()


def _wrong_unit(rows: list[dict[str, Any]]) -> None:
    variable = Path(rows[0]["path"]).stem
    rows[0]["variables"][variable]["attributes"]["units"] = "fraction"


def _wrong_fill(rows: list[dict[str, Any]]) -> None:
    variable = Path(rows[0]["path"]).stem
    rows[0]["variables"][variable]["attributes"]["_FillValue"] = 0.0


def _wrong_calendar(rows: list[dict[str, Any]]) -> None:
    rows[0]["variables"]["time"]["attributes"]["calendar"] = "proleptic_gregorian"


def _wrong_release(rows: list[dict[str, Any]]) -> None:
    rows[0]["attributes"]["version"] = "HYDE3.5"


def _wrong_scenario(rows: list[dict[str, Any]]) -> None:
    rows[0]["path"] = rows[0]["path"].replace("_base/", "_upper/")


@pytest.mark.parametrize(
    ("mutation", "reason"),
    [
        (_wrong_file_identity, "hyde_netcdf_file_identity_invalid"),
        (_wrong_dimension, "hyde_netcdf_axis_dimensions_invalid"),
        (_wrong_data_order, "hyde_netcdf_data_dimensions_invalid"),
        (_wrong_axis_order, "hyde_netcdf_axis_order_invalid"),
        (_wrong_unit, "hyde_netcdf_variable_declaration_invalid"),
        (_wrong_fill, "hyde_netcdf_variable_declaration_invalid"),
        (_wrong_calendar, "hyde_netcdf_axis_identity_invalid"),
        (_wrong_release, "hyde_netcdf_header_claim_invalid"),
        (_wrong_scenario, "hyde_netcdf_variable_closure_invalid"),
    ],
    ids=[
        "identity",
        "dimension",
        "data-order",
        "axis-order",
        "unit",
        "fill",
        "calendar",
        "release",
        "scenario",
    ],
)
def test_rehashed_semantic_mutations_are_refused(
    tmp_path: Path, mutation: Callable[[list[dict[str, Any]]], None], reason: str
) -> None:
    inputs = write_inputs(tmp_path)
    rewrite_headers(inputs, mutation)
    header = inputs["header_inventory_path"]
    conflict = inputs["conflict_report_path"]
    assert isinstance(header, Path) and isinstance(conflict, Path)
    assert (
        json.loads(conflict.read_bytes())["inputs"][0]["bytes"] == header.stat().st_size
    )
    with pytest.raises(IntakeRefusal, match=reason):
        _read(inputs)


def test_rehashed_scenario_confidence_relabelling_is_refused(tmp_path: Path) -> None:
    inputs = write_inputs(tmp_path)

    def mutate(value: dict[str, Any]) -> None:
        value["scenario_semantics"]["confidence_bounds_status"] = "declared"

    rewrite_json(inputs, "conflict_report", mutate)
    with pytest.raises(IntakeRefusal):
        _read(inputs)


@pytest.mark.parametrize("value", [10**400, -(10**400)], ids=["positive", "negative"])
@pytest.mark.parametrize("field", ["coordinate", "fill"])
def test_extreme_declaration_number_refuses_instead_of_overflowing(
    tmp_path: Path, value: int, field: str
) -> None:
    inputs = write_inputs(tmp_path)

    def mutate(rows: list[dict[str, Any]]) -> None:
        if field == "coordinate":
            rows[0]["variables"]["lon"]["coordinate_values"][0] = value
        else:
            variable = Path(rows[0]["path"]).stem
            rows[0]["variables"][variable]["attributes"]["_FillValue"] = value

    rewrite_headers(inputs, mutate)
    with pytest.raises(IntakeRefusal, match="hyde_netcdf_number_invalid"):
        _read(inputs)


def test_digest_mismatch_refuses_before_parsing(tmp_path: Path) -> None:
    inputs = write_inputs(tmp_path)
    inputs["expected_header_inventory_sha256"] = "f" * 64
    with pytest.raises(IntakeRefusal):
        _read(inputs)


def test_direct_product_forgery_is_refused() -> None:
    with pytest.raises(IntakeRefusal):
        HydeNetcdfDeclarationInventory(
            input_sha256=(),
            custody_manifest_sha256="a" * 64,
            dataset_inventory_sha256="b" * 64,
            dataset_file_count=0,
            dataset_byte_count=0,
            axes=(),
            files=(),
            conflicts=(),
        )
