"""Sequence age ordering requires the exact native source claim."""

from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.nordic.sequence_support import (
    _bind_native_age_claim,
)


def test_exact_source_age_is_bound_to_selected_claim() -> None:
    raw = {"age": Decimal("100.125"), "agetype": "Calendar years BP"}
    claim = {"source_payload": dict(raw), "source_age_value": Decimal("100.125")}
    assert _bind_native_age_claim(claim, [raw]) == Decimal("100.125")


def test_rounded_source_age_cannot_become_a_sequence_point() -> None:
    original = {"age": Decimal("100.000000000000002"), "agetype": "Calendar years BP"}
    rounded = {"age": Decimal("100.0"), "agetype": "Calendar years BP"}
    claim = {"source_payload": rounded, "source_age_value": Decimal("100.0")}
    with pytest.raises(ValueError, match="native age claim does not uniquely match"):
        _bind_native_age_claim(claim, [original])


def test_native_claim_matching_refuses_missing_duplicate_and_changed_projection() -> (
    None
):
    raw = {"age": Decimal("100.25"), "agetype": "Calendar years BP"}
    claim = {"source_payload": dict(raw), "source_age_value": Decimal("100.25")}
    for candidates in ([], [raw, dict(raw)]):
        with pytest.raises(
            ValueError, match="native age claim does not uniquely match"
        ):
            _bind_native_age_claim(claim, candidates)
    claim["source_age_value"] = Decimal("100.5")
    with pytest.raises(ValueError, match="native age projection differs"):
        _bind_native_age_claim(claim, [raw])


def test_exact_decimal_strings_remain_source_values() -> None:
    raw = {"age": "100.000000000000002", "agetype": "Calendar years BP"}
    claim = {"source_payload": dict(raw), "source_age_value": raw["age"]}
    assert _bind_native_age_claim(claim, [raw]) == "100.000000000000002"


def _raw_archive(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    samples: list[dict[str, Any]] | None = None,
) -> tuple[Any, Path, dict[str, dict[str, str]]]:
    import hashlib
    import json

    from bijux_pollenomics.collection.sources.neotoma.production.validation import (
        canonical_digest,
    )
    from bijux_pollenomics_dev.source_completion.nordic import sequence_support as owner

    root = tmp_path / owner.RAW
    root.mkdir(parents=True)
    if samples is None:
        samples = [
            {
                "sampleid": 1,
                "depth": "1.000000000000002",
                "ages": [{"age": "100.000000000000002"}],
            }
        ]
    part = {
        "rows": [
            {
                "site": {
                    "siteid": 2,
                    "collectionunit": {
                        "collectionunitid": 3,
                        "dataset": {"datasetid": 4, "samples": samples},
                    },
                }
            }
        ]
    }
    payload = json.dumps(part).encode()
    (root / "part-001.json").write_bytes(payload)
    manifest = json.dumps(
        {"parts": [{"filename": "part-001.json", "part_number": 1, "row_count": 1}]}
    ).encode()
    (root / "manifest.json").write_bytes(manifest)
    identity = {
        "schema": "neotoma-raw-content-identity.v1",
        "manifest_sha256": hashlib.sha256(manifest).hexdigest(),
        "parts": [
            {
                "filename": "part-001.json",
                "sha256": hashlib.sha256(payload).hexdigest(),
                "row_count": 1,
            }
        ],
    }
    monkeypatch.setattr(
        owner, "SOURCE_SNAPSHOT", f"sha256:{canonical_digest(identity)}"
    )
    captured = {
        "neotoma:sample:1": {
            "site_id": "neotoma:site:2",
            "collection_unit_id": "neotoma:collection-unit:3",
            "dataset_id": "neotoma:dataset:4",
            "source_depth": "1.000000000000002",
        }
    }
    return owner, root, captured


def test_raw_age_index_binds_source_snapshot_and_physical_owner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner, _, captured = _raw_archive(tmp_path, monkeypatch)
    inputs: dict[str, str] = {}
    result = owner._source_age_index(tmp_path, captured, inputs)
    assert result["neotoma:sample:1"][0]["age"] == "100.000000000000002"
    assert set(inputs) == {
        str(owner.RAW / "manifest.json"),
        str(owner.RAW / "part-001.json"),
    }


def test_raw_age_index_refuses_changed_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner, root, captured = _raw_archive(tmp_path, monkeypatch)
    path = root / "part-001.json"
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="Raw source snapshot differs"):
        owner._source_age_index(tmp_path, captured, {})


@pytest.mark.parametrize("failure", ["duplicate", "missing", "foreign_owner"])
def test_raw_age_index_refuses_missing_duplicate_or_foreign_sample(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    samples = (
        []
        if failure == "missing"
        else [{"sampleid": 1, "depth": "1.000000000000002", "ages": []}]
        * (2 if failure == "duplicate" else 1)
    )
    owner, _, captured = _raw_archive(tmp_path, monkeypatch, samples=samples)
    if failure == "foreign_owner":
        captured["neotoma:sample:1"]["site_id"] = "neotoma:site:999"
    with pytest.raises(ValueError, match="raw sample|Raw source sample|Raw sample"):
        owner._source_age_index(tmp_path, captured, {})


def test_raw_age_index_refuses_changed_depth_before_ordering(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner, _, captured = _raw_archive(tmp_path, monkeypatch)
    captured["neotoma:sample:1"]["source_depth"] = "1.0"
    with pytest.raises(ValueError, match="Raw sample depth projection differs"):
        owner._source_age_index(tmp_path, captured, {})
