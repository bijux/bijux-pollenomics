"""Exercise the closed panel and its controlled private reader."""

from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.temporal_pooling.aliquots.diagnostics import (
    pool,
    summarize_window,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.temporal_pooling.aliquots.source import (
    InputRows,
    _native_count,
)


def _sample(sid: int, b: int, p: int, age: int) -> dict[str, Any]:
    return {
        "dataset_id": 1,
        "collection_unit_id": 2,
        "sample_id": sid,
        "analysis_unit_id": sid + 100,
        "chronology_id": 3,
        "chronology_claim_id": f"claim:{sid}",
        "window_index": 0,
        "source_age_cal_bp": str(age),
        "betula_nisp": b,
        "poaceae_nisp": p,
        "status": "included_literal_panel",
        "source_use_status": "permitted",
        "terrestrial_denominator_status": "not_admitted",
        "source_count_method_status": "unresolved_source_protocol_required",
    }


def _inputs() -> InputRows:
    return InputRows(
        [
            {
                "native_dataset_id": 1,
                "native_collection_unit_id": 2,
                "reference_chronology_id": 3,
                "alternative_chronology_id": 4,
                "window_index": 0,
                "younger_cal_bp": 0,
                "older_cal_bp_exclusive": 350,
                "reference_samples": 2,
                "alternative_samples": 0,
            }
        ],
        [
            _sample(10, 1, 9, 100),
            _sample(20, 90, 10, 200),
            dict(
                _sample(30, 0, 0, 220),
                chronology_id=4,
                betula_nisp=None,
                poaceae_nisp=None,
                status="literal_panel_missing_or_ambiguous",
            ),
        ],
        {"source": "controlled_two_aliquot_fixture"},
    )


def test_unequal_counts_are_pooled_and_dominant_age_moves() -> None:
    """Keep the sample-weighted answer, count pool and removal distinct."""
    windows, samples = pool(_inputs())
    supported, unavailable = windows
    assert supported["pooled_betula_fraction"] == "91/110"
    assert supported["equal_aliquot_betula_fraction"] == "1/2"
    assert supported["largest_panel_fraction"] == "10/11"
    assert supported["effective_aliquots"] == "121/101"
    assert supported["drop_sample_id"] == 20
    assert supported["after_drop_betula_fraction"] == "1/10"
    assert supported["effective_age_cal_bp"] == "2100/11"
    assert supported["after_drop_effective_age_cal_bp"] == "100"
    assert supported["drop_effective_age_difference_years"] == "-1000/11"
    assert supported["terrestrial_fraction_status"] == "unavailable_original_sum"
    assert unavailable["panel_nisp"] is None
    assert unavailable["pooled_betula_fraction"] is None
    assert [row["count_contribution_fraction"] for row in samples] == [
        "1/11",
        "10/11",
        None,
    ]


def test_repeated_analysis_unit_refuses_even_under_another_sample_id() -> None:
    """Refuse aliases before the denominator can be inflated."""
    witness = _inputs()
    alias = {**witness.samples[0], "sample_id": 99, "window_index": 1}
    with pytest.raises(ValueError, match="repeated physical aliquot"):
        pool(InputRows(witness.windows, [*witness.samples, alias], witness.identity))


def test_one_aliquot_leaves_missing_and_tied_removal_is_explicit() -> None:
    """Report all tied contributors and leave the one-aliquot removal empty."""
    one = summarize_window([_sample(1, 1, 9, 100)])
    assert one["drop_status"] == "one_aliquot_leaves_empty_panel"
    assert one["after_drop_betula_fraction"] is None
    two = summarize_window([_sample(2, 1, 9, 100), _sample(1, 8, 2, 200)])
    assert two["dominant_sample_ids"] == [1, 2]
    assert two["drop_sample_id"] == 1
    assert two["majority_from_one_aliquot"] is False
    assert two["after_drop_betula_fraction"] == "1/10"


def test_equal_numeric_count_cannot_replace_the_native_datum() -> None:
    """Match both native ordinal and taxon identity independently of value."""
    original = {
        "source_reported_name": "Betula",
        "source_taxon_id": 29,
        "exact_integer": "965",
        "native_source_locator": '{"datum":35}',
    }
    recorded = {"count": 965, "native_taxon_id": 29, "native_datum_ordinal": 35}
    assert _native_count([original], recorded, "Betula") == 965
    with pytest.raises(ValueError, match="differs from the native datum"):
        _native_count(
            [{**original, "native_source_locator": '{"datum":34}'}], recorded, "Betula"
        )
    with pytest.raises(ValueError, match="missing or ambiguous"):
        _native_count([original, original], recorded, "Betula")


def test_private_reader_rejects_resealed_changed_pool_and_refusal(
    tmp_path: Path,
) -> None:
    """Verify row coverage even if the altered Parquet's digest is resealed."""
    pa = pytest.importorskip("pyarrow")
    pq = pytest.importorskip("pyarrow.parquet")
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.temporal_pooling.aliquots.products import (
        publish,
        verify,
    )

    repository = tmp_path.resolve()
    root = repository / "artifacts"
    root.mkdir()
    bundle = root / "pooling-review"
    inputs = _inputs()
    assert publish(repository, bundle, inputs) == verify(repository, bundle, inputs)
    for name in ("pooled-counts.parquet", "sample-dispositions.parquet"):
        path = bundle / name
        original = path.read_bytes()
        receipt = bundle / "manifest.json"
        old = receipt.read_bytes()
        table = pq.read_table(path)
        rows = table.to_pylist()
        if name == "pooled-counts.parquet":
            rows[0]["pooled_betula_fraction"] = "1/2"
        else:
            rows.pop()
        pq.write_table(pa.Table.from_pylist(rows, schema=table.schema), path)
        changed = json.loads(old)
        changed["product_sha256"][name] = sha256(path.read_bytes()).hexdigest()
        receipt.write_text(json.dumps(changed, sort_keys=True, indent=2) + "\n")
        with pytest.raises(ValueError, match="Pooling source rows or schema differ"):
            verify(repository, bundle, inputs)
        path.write_bytes(original)
        receipt.write_bytes(old)
