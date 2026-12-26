from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics.collection.sources.neotoma.lineage import (
    write_neotoma_compact_lineage,
)
from bijux_pollenomics.collection.sources.neotoma.materialization import (
    materialize_neotoma_relational_snapshot,
)
from bijux_pollenomics.collection.sources.neotoma.production import (
    NeotomaProductionConfig,
    run_neotoma_relational_production,
)
from bijux_pollenomics.collection.sources.neotoma.refresh_review import (
    build_neotoma_refresh_baseline,
    build_neotoma_refresh_review,
)
from bijux_pollenomics.collection.sources.neotoma.refresh_review.comparison_evidence import (
    _selections,
    build_neotoma_refresh_comparison_evidence,
    selection_change_counts,
)
from bijux_pollenomics.collection.sources.neotoma.relational import (
    build_neotoma_relational_snapshot,
)
from bijux_pollenomics.evidence.sources.neotoma import (
    validate_neotoma_relational_materialization,
)
from tests.support.neotoma import download_row
from tests.support.neotoma.relational_shapes import nested

from ..test_neotoma_lineage_review import _fixture
from ..test_neotoma_production import _boundary_authority, _raw_archive


def test_selection_counts_preserve_unknown_and_changed_identities() -> None:
    prior = {"a": False, "b": True, "c": None, "d": True, "e": None, "removed": True}
    candidate = {"a": True, "b": False, "c": True, "d": None, "e": None, "added": False}
    assert selection_change_counts(prior, candidate) == {
        "matched": 5,
        "false_to_true": 1,
        "true_to_false": 1,
        "unknown_to_known": 1,
        "known_to_unknown": 1,
        "unchanged_known": 0,
        "unchanged_unknown": 1,
        "prior_only": 1,
        "candidate_only": 1,
    }


@pytest.mark.parametrize("bad", [0, 1, "true", [], {}])
def test_selection_rejects_non_boolean_values(bad: object) -> None:
    with pytest.raises(ValueError, match="boolean or null"):
        selection_change_counts({"id": bad}, {"id": True})


@pytest.mark.parametrize("case", ["duplicate", "missing", "mutated"])
def test_chronology_part_requires_unique_complete_and_unchanged_rows(
    tmp_path: Path, case: str
) -> None:
    rows: list[dict[str, object]] = [
        {"chronology_id": "id", "selected_by_collection_unit_reference": True}
    ]
    if case == "duplicate":
        rows.append(dict(rows[0]))
    elif case == "missing":
        rows[0].pop("selected_by_collection_unit_reference")
    path = tmp_path / "chronologies.json"
    body = json.dumps({"rows": rows}).encode()
    path.write_bytes(body if case != "mutated" else body + b" ")
    manifest = {
        "surfaces": {
            "chronologies": {
                "parts": [
                    {"path": path.name, "sha256": hashlib.sha256(body).hexdigest()}
                ]
            }
        }
    }
    with pytest.raises(
        ValueError,
        match={
            "duplicate": "duplicate or invalid",
            "missing": "missing chronology selection",
            "mutated": "changed during comparison",
        }[case],
    ):
        _selections(tmp_path, manifest)


def test_rehashed_materializations_compare_selection_without_proving_source_execution(
    tmp_path: Path,
) -> None:
    source = download_row()
    unit = nested(source, "site", "collectionunit")
    unit["defaultchronology"] = None
    unit["chronologies"] = [
        {"chronology": {"chronologyid": None, "chronology": None, "chroncontrols": []}}
    ]
    candidate = build_neotoma_relational_snapshot(
        [source], source_snapshot_id="sha256:fixture", build_id="fixture"
    )
    prior = copy.deepcopy(candidate)
    cast(list[dict[str, object]], prior["chronologies"])[0][
        "selected_by_collection_unit_reference"
    ] = True
    first, second = tmp_path / "prior", tmp_path / "candidate"
    materialize_neotoma_relational_snapshot(first, prior)
    materialize_neotoma_relational_snapshot(second, candidate)
    first_manifest = validate_neotoma_relational_materialization(first)
    second_manifest = validate_neotoma_relational_materialization(second)
    counts = selection_change_counts(
        _selections(first, first_manifest), _selections(second, second_manifest)
    )
    assert counts["true_to_false"] == 1
    assert counts["matched"] == 1


def test_actual_materializations_bind_review_and_declared_candidate_config(
    tmp_path: Path,
) -> None:
    raw, prior_root, compact, prior_lineage = _fixture(tmp_path)
    boundary = tmp_path / "boundary"
    _boundary_authority(boundary)
    output = tmp_path / "candidate"
    run_neotoma_relational_production(
        raw_archive_root=raw,
        boundary_root=boundary,
        output_root=output,
        approved_output_parent=tmp_path,
    )
    candidate_lineage = tmp_path / "candidate-lineage.json"
    write_neotoma_compact_lineage(
        candidate_lineage,
        compact_geojson_path=compact,
        relational_root=output,
        raw_archive_root=raw,
    )
    prior = build_neotoma_refresh_baseline(
        raw_archive_root=raw,
        relational_root=prior_root,
        compact_geojson_path=compact,
        lineage_path=prior_lineage,
    )
    candidate = build_neotoma_refresh_baseline(
        raw_archive_root=raw,
        relational_root=output,
        compact_geojson_path=compact,
        lineage_path=candidate_lineage,
    )
    kwargs: dict[str, Any] = {
        "prior_baseline": prior,
        "candidate_baseline": candidate,
        "prior_relational_root": prior_root,
        "candidate_relational_root": output,
        "raw_archive_root": raw,
        "candidate_boundary_root": boundary,
        "requested_config": NeotomaProductionConfig(),
        "asserted_producer_revision": "asserted",
        "asserted_command": "synthetic",
        "asserted_source_sha256": {"producer.py": "0" * 64},
    }
    evidence = build_neotoma_refresh_comparison_evidence(**kwargs)
    assert evidence["review"] == build_neotoma_refresh_review(prior, candidate)
    assert evidence["review"]["baseline_update_permitted"] is False
    assert evidence["execution_attested"] is False
    assert evidence["loaded_code_attested"] is False
    assert evidence["asserted_source_hashes_verified"] is False
    assert cast(dict[str, object], evidence["caller_assertions"])["source_sha256"] == {
        "producer.py": "0" * 64
    }
    assert evidence["atomic_input_snapshot_attested"] is False
    assert evidence["actual_execution_inputs_attested"] is False
    with pytest.raises(ValueError, match="declared config"):
        build_neotoma_refresh_comparison_evidence(
            **{**kwargs, "requested_config": NeotomaProductionConfig(rows_per_part=1)}
        )
    with pytest.raises(ValueError, match="asserted source identities"):
        build_neotoma_refresh_comparison_evidence(
            **{**kwargs, "asserted_source_sha256": {"producer.py": "not-a-hash"}}
        )
    other_raw = tmp_path / "other-raw"
    _raw_archive(other_raw)
    with pytest.raises(ValueError, match="raw archive and materialization"):
        build_neotoma_refresh_comparison_evidence(
            **{**kwargs, "raw_archive_root": other_raw}
        )
    boundary_file = boundary / "raw/sweden.geojson"
    original_boundary = boundary_file.read_bytes()
    boundary_file.write_bytes(original_boundary + b" ")
    with pytest.raises(ValueError, match="digest mismatch"):
        build_neotoma_refresh_comparison_evidence(**kwargs)
    boundary_file.write_bytes(original_boundary)
    raw_part = raw / "part-001.json"
    raw_original = raw_part.read_bytes()
    raw_part.write_bytes(raw_original + b" ")
    with pytest.raises(ValueError):
        build_neotoma_refresh_comparison_evidence(**kwargs)
    raw_part.write_bytes(raw_original)
    site_part = output / "surfaces/sites/part-00001.json"
    site_part.write_bytes(site_part.read_bytes() + b" ")
    with pytest.raises(ValueError):
        build_neotoma_refresh_comparison_evidence(**kwargs)
