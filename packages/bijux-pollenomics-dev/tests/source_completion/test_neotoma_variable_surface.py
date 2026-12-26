"""Native Neotoma taxon keys remain distinct from reviewed taxonomic choices."""

from __future__ import annotations

import copy
import itertools
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.neotoma_variable_surface import (
    reconcile,
)


def _datum() -> dict[str, object]:
    return {
        "taxonid": 309,
        "variablename": "Typha latifolia",
        "taxongroup": "Vascular plants",
        "ecologicalgroup": "AQVP",
        "element": "pollen",
        "elementtype": "pollen",
        "units": "NISP",
        "value": 1,
    }


def _variable() -> dict[str, object]:
    return {
        "variable_id": "neotoma:variable:309",
        "source_taxon_id": 309,
        "source_reported_name": "Typha latifolia",
        "source_semantics": [
            {
                "source_taxon_group": "Vascular plants",
                "source_ecological_group": "AQVP",
                "source_element": "pollen",
                "source_element_type": "pollen",
            }
        ],
        "source_units": ["NISP"],
    }


def test_native_variable_attributes_and_source_nulls_are_exact() -> None:
    datum = _datum()
    variable = _variable()
    result = reconcile([datum], [variable], [])
    assert result["match"]
    assert result["native_datum_rows"] == 1
    assert result["native_variable_count"] == 1
    assert result["source_taxon_group_datum_counts"] == {"Vascular plants": 1}

    changed = copy.deepcopy(variable)
    semantics = changed["source_semantics"]
    assert isinstance(semantics, list)
    first_semantics = semantics[0]
    assert isinstance(first_semantics, dict)
    first_semantics["source_taxon_group"] = None
    mismatch = reconcile([datum], [changed], [])
    assert not mismatch["match"]
    assert mismatch["attribute_mismatches"] == [
        {"variable_id": "neotoma:variable:309", "fields": ["source_semantics"]}
    ]


def test_name_variant_requires_a_real_identity_conflict() -> None:
    datum = _datum()
    alternate = {**datum, "variablename": "Typha cf. latifolia", "value": 2}
    without_ledger = reconcile([datum, alternate], [_variable()], [])
    assert not without_ledger["match"]
    assert without_ledger["name_variant_variable_ids"] == ["neotoma:variable:309"]
    assert without_ledger["missing_identity_conflict_rows"] == [
        {
            "variable_id": "neotoma:variable:309",
            "incoming_identity": {"taxon_id": 309, "name": "Typha cf. latifolia"},
        }
    ]

    ledger = [
        {
            "conflict_kind": "variable_identity_conflict",
            "subject_id": "neotoma:variable:309",
            "detail": {
                "existing_taxon_id": 309,
                "incoming_taxon_id": 309,
                "existing_name": "Typha latifolia",
                "incoming_name": "Typha cf. latifolia",
            },
        }
    ]
    assert reconcile([datum, alternate], [_variable()], ledger)["match"]


def test_unidentified_taxon_is_retained_as_an_explicit_native_key() -> None:
    datum = {**_datum(), "taxonid": None, "variablename": "unknown type"}
    from bijux_pollenomics.collection.sources.neotoma.relational.variables import (
        variable_id,
    )

    variable = {
        **_variable(),
        "variable_id": variable_id(datum),
        "source_taxon_id": None,
        "source_reported_name": "unknown type",
    }
    result = reconcile([datum], [variable], [])
    assert result["match"]
    assert result["unidentified_taxon_variable_ids"] == [variable_id(datum)]


def _canonical_case() -> tuple[
    list[dict[str, object]], dict[str, object], dict[str, object]
]:
    datums = [
        {**_datum(), "variablename": label}
        for label in ["Name B", "Name A", "Name B", "Name C"]
    ]
    variable = {**_variable(), "source_reported_name": "Name A"}
    ledger: dict[str, object] = {
        "conflict_kind": "variable_identity_conflict",
        "subject_id": "neotoma:variable:309",
        "detail": {
            "resolution": "canonical_minimum",
            "variants": [
                {"source_taxon_id": 309, "source_reported_name": label}
                for label in ["Name A", "Name B", "Name C"]
            ],
        },
    }
    return datums, variable, ledger


def test_canonical_variable_reconciliation_is_independent_of_native_arrival() -> None:
    datums, variable, ledger = _canonical_case()
    for permutation in itertools.permutations(datums):
        result = reconcile(permutation, [variable], [ledger])
        assert result["match"], result
        assert result["native_datum_rows"] == 4
        assert result["variable_identity_conflict_rows"] == 1


@pytest.mark.parametrize(
    "change",
    [
        "missing",
        "foreign",
        "duplicate",
        "reversed",
        "representative",
        "repeated_ledger",
    ],
)
def test_canonical_ledger_requires_exact_native_variants(change: str) -> None:
    datums, variable, ledger = _canonical_case()
    detail = ledger["detail"]
    assert isinstance(detail, dict)
    variants = detail["variants"]
    assert isinstance(variants, list)
    if change == "missing":
        variants.pop()
    elif change == "foreign":
        variants.append(
            {"source_taxon_id": 309, "source_reported_name": "Foreign name"}
        )
    elif change == "duplicate":
        variants.append(copy.deepcopy(variants[0]))
    elif change == "reversed":
        variants.reverse()
    elif change == "representative":
        variable["source_reported_name"] = "Name B"
    ledger_rows = (
        [ledger, copy.deepcopy(ledger)] if change == "repeated_ledger" else [ledger]
    )
    assert not reconcile(datums, [variable], ledger_rows)["match"]


def test_real_builder_canonical_ledger_reconciles_all_generated_datums() -> None:
    from bijux_pollenomics.collection.sources.neotoma.relational import (
        build_neotoma_relational_snapshot,
    )
    from bijux_pollenomics_dev.source_completion.neotoma_variable_surface import (
        native_datums,
    )

    datums, _, _ = _canonical_case()
    source = [
        {
            "site": {
                "siteid": 1,
                "collectionunit": {
                    "collectionunitid": 2,
                    "dataset": {
                        "datasetid": 3,
                        "samples": [{"sampleid": 4, "datum": datums}],
                    },
                },
            }
        }
    ]
    snapshot = build_neotoma_relational_snapshot(
        source,
        source_snapshot_id="generated-native-variables",
        build_id="generated-native-variables",
    )
    variables, conflicts = snapshot["variables"], snapshot["conflicts"]
    assert isinstance(variables, list) and isinstance(conflicts, list)
    result = reconcile(native_datums(source), variables, conflicts)
    assert result["match"], result
    assert result["native_datum_rows"] == 4
    observations = snapshot["observations"]
    assert isinstance(observations, list) and len(observations) == 4


def test_v2_variable_surface_discloses_and_refuses_quarantined_selected_owner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json
    import sys

    from bijux_pollenomics.collection.sources.neotoma.source_ownership import receipt
    from bijux_pollenomics_dev.source_completion import (
        neotoma_variable_surface as surface,
    )

    raw = tmp_path / "data/neotoma/raw/neotoma_pollen_dataset_downloads"
    relational = tmp_path / "data/neotoma/relational"
    raw.mkdir(parents=True)
    relational.mkdir(parents=True)
    (raw / "manifest.json").write_text("{}")
    (relational / "manifest.json").write_text("{}")
    monkeypatch.setattr(
        surface, "load_validated_neotoma_raw_archive", lambda root: ([], "source")
    )
    monkeypatch.setattr(
        surface,
        "validate_neotoma_relational_materialization",
        lambda root: {
            "source_snapshot_id": "source",
            "surfaces": {"variables": {"parts": []}, "conflicts": {"parts": []}},
            "materialization_sha256": "fixture",
            "build_id": "fixture",
        },
    )
    monkeypatch.setattr(
        receipt,
        "capture_marked_archive_dispositions",
        lambda root, rows: (
            {
                "schema_version": "neotoma-request-bound-dispositions.v2",
                "selected_dataset_count": 1,
                "archived_dataset_count": 1,
                "accepted_dataset_count": 1,
                "dispositions": [{"status": "unresolved_inventory"}],
            },
            (),
        ),
    )
    result = surface.build(tmp_path)
    assert result["source_scope"] == "strict_archive_only"
    correspondence = result["selected_owner_correspondence"]
    assert isinstance(correspondence, dict)
    assert correspondence["status"] == "quarantined"
    assert correspondence["selected_datasets"] is None
    assert correspondence["unresolved_inventory_occurrences"] == 1
    output = tmp_path / "artifacts" / "variable-report.json"
    monkeypatch.setattr(
        sys,
        "argv",
        ["variable-surface", "--repository", str(tmp_path), "--output", str(output)],
    )
    with pytest.raises(SystemExit) as error:
        surface.main()
    assert error.value.code == 1
    assert (
        json.loads(output.read_bytes())["selected_owner_correspondence"]["status"]
        == "quarantined"
    )


def test_outer_only_dataset_preserves_native_datum_occurrences() -> None:
    from bijux_pollenomics_dev.source_completion.neotoma_variable_surface import (
        native_datums,
    )

    datum = {"taxonid": 309, "variablename": "Typha", "units": "NISP", "value": 3}
    row: dict[str, Any] = {
        "site": {
            "dataset": {"datasetid": 1, "samples": [{"sampleid": 2, "datum": [datum]}]},
            "collectionunit": {"collectionunitid": 3},
        }
    }
    assert list(native_datums([row])) == [datum]
    row["site"]["collectionunit"]["dataset"] = None
    with pytest.raises(ValueError, match="dataset"):
        list(native_datums([row]))
