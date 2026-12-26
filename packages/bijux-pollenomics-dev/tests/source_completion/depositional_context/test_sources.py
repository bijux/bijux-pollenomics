"""Context projections retain source owners, blank windows and country frames."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.evidence.source_custody import SourceRow
from bijux_pollenomics_dev.source_completion.depositional_context.publication import (
    publication_roles,
)
from bijux_pollenomics_dev.source_completion.depositional_context.sources import (
    neotoma_roles,
    read_bridge,
)


def _publication(edition: str = "937075", identity: str = "source!2") -> dict[str, Any]:
    return {
        "source_id": identity,
        "edition": edition,
        "workbook": "source.xlsx",
        "reported_country": "Sweden",
        "normalized_country_projection": "",
        "country_basis": "native_reported_country",
        "swedish_centre_member": False,
        "native_cells": {"C": "lake/bog", "H": "L", "I": "B", "L": "12", "M": "12"},
        "native_header_cells": {
            "1": {
                "C": "siteType",
                "H": "Basin type"
                if edition == "900966"
                else "Basin type (ie. Lake or Bog)",
                "I": "",
                "J": "",
                "M": "No. of dates",
            },
            "2": {
                "H": "0-100 cal BP",
                "I": "100-350 cal BP",
                "J": "350-700 cal BP",
                "M": "",
            },
        },
    }


def test_publication_keeps_country_membership_independent_of_centre() -> None:
    first, second = _publication(), _publication(identity="other!2")
    second.update(reported_country="Norway", swedish_centre_member=True)
    rows = publication_roles([first, second])
    assert len(rows) == 1
    assert rows[0].source_record_id == first["source_id"]
    assert rows[0].literal_context == "lake/bog"
    assert rows[0].context_class == "mixed"
    assert rows[0].model_radius_m is None
    assert rows[0].publication_sample_claim_raw == "12"
    assert rows[0].registered_sample_rows is None
    assert rows[0].source_period is None


def test_native_context_column_owner_stops_before_chronology_count() -> None:
    rows = publication_roles([_publication("897303")])
    assert [row.literal_context for row in rows] == ["L", "B", None]
    assert [row.context_class for row in rows] == ["lake", "bog", "unknown"]
    assert [row.source_period for row in rows] == [
        "0-100 cal BP",
        "100-350 cal BP",
        "350-700 cal BP",
    ]
    assert all("M" not in row.source_locator for row in rows)


@pytest.mark.parametrize(
    ("literal", "category"),
    [("Lake", "lake"), ("Bog", "bog"), ("Bog/Lake", "mixed"), (None, "unknown")],
)
def test_marquer_retains_literal_basin_context_without_a_timeless_model(
    literal: str | None, category: str
) -> None:
    source = _publication("900966")
    if literal is None:
        del source["native_cells"]["H"]
    else:
        source["native_cells"]["H"] = literal
    row = publication_roles([source])[0]
    assert row.literal_context == literal
    assert row.context_class == category
    assert row.source_locator.endswith(":H")
    assert row.model_radius_m is None
    assert row.dated_regime_status == "not_established"
    assert row.publication_sample_claim_raw is None
    source["native_header_cells"]["1"]["H"] = "unrelated field"
    with pytest.raises(ValueError, match="native header"):
        publication_roles([source])


def test_publication_refuses_missing_context_headers_and_repeated_id() -> None:
    row = _publication("897303")
    del row["native_header_cells"]["2"]["H"]
    with pytest.raises(ValueError, match="source label"):
        publication_roles([row])
    with pytest.raises(ValueError, match="repeated"):
        publication_roles([_publication(), _publication()])


def _unit(identifier: str, site: str, literal: str | None) -> SourceRow:
    return SourceRow(
        "collection_units",
        "surfaces/collection_units/part.json",
        0,
        json.dumps(
            {
                "collection_unit_id": identifier,
                "site_id": site,
                "source_payload": {"depositionalenvironment": literal},
            }
        ).encode(),
    )


def test_bridge_accepts_relative_directory_and_refuses_redirected_authority(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = tmp_path / "bridge"
    directory.mkdir()
    raw = b"source_id,native_cells,native_header_cells\n"
    (directory / "sequence-grid-bridge.csv").write_bytes(raw)
    manifest = json.dumps(
        {
            "schema_version": "swedish-publication-bridge.v1",
            "native_source_rows": 0,
            "product_sha256": {
                "sequence-grid-bridge.csv": hashlib.sha256(raw).hexdigest()
            },
        }
    ).encode()
    (directory / "manifest.json").write_bytes(manifest)
    digest = hashlib.sha256(manifest).hexdigest()
    monkeypatch.chdir(tmp_path)
    assert read_bridge(Path("bridge"), digest)[0] == []
    Path("alias").symlink_to(directory, target_is_directory=True)
    with pytest.raises(ValueError, match="symlink"):
        read_bridge(Path("alias"), digest)
    with pytest.raises(ValueError, match="identity"):
        read_bridge(Path("bridge"), "0" * 64)


def test_neotoma_preserves_selected_owners_and_missing_context() -> None:
    register: list[dict[str, Any]] = [
        {
            "entity_kind": "collection_unit",
            "collection_unit_id": identifier,
            "site_id": site,
            "country_decision_status": status,
        }
        for identifier, site, status in [
            ("u", "s", "assigned"),
            ("v", "t", "unresolved"),
        ]
    ]
    rows = neotoma_roles(
        register,
        [
            _unit("u", "s", "Raised Bog"),
            _unit("v", "t", None),
            _unit("outside", "x", "lake"),
        ],
    )
    assert len(rows) == 2
    assert rows[0].context_class == "bog"
    assert rows[1].context_class == "unknown"
    assert rows[1].country_status == "unresolved"
    assert all(row.model_radius_m is None for row in rows)
    assert all(row.registered_sample_rows == 0 for row in rows)
    sample = {
        "entity_kind": "sample",
        "sample_id": "sample",
        "collection_unit_id": "u",
        "site_id": "s",
    }
    counted = neotoma_roles(
        [*register, sample], [_unit("u", "s", "Raised Bog"), _unit("v", "t", None)]
    )
    assert counted[0].registered_sample_rows == 1
    assert counted[0].sample_support_status == "not_count_admission"
    with pytest.raises(ValueError, match="sample context ownership"):
        neotoma_roles(
            [*register, dict(sample, site_id="t")],
            [_unit("u", "s", "Bog"), _unit("v", "t", None)],
        )
    with pytest.raises(ValueError, match="owner"):
        neotoma_roles(register, [_unit("u", "t", "Raised Bog"), _unit("v", "s", None)])
    with pytest.raises(ValueError, match="missing"):
        neotoma_roles(register, [_unit("u", "s", "Raised Bog")])
    with pytest.raises(ValueError, match="repeats"):
        neotoma_roles(register, [_unit("u", "s", "Bog"), _unit("u", "s", "Bog")])
