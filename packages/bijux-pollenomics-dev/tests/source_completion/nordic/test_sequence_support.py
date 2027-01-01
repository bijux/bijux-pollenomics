"""Analytical native-count support controls without sequence-arrival assumptions."""

from __future__ import annotations

from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.nordic.sequence_support import (
    DEPTH_UNIT,
    _decimal,
    _index,
    _revision,
    scope_support,
)


def _sample(sid: str, depth: object, age: object) -> dict[str, Any]:
    return {
        "sample_id": sid,
        "source_depth": depth,
        "source_age_bp": age,
        "age_type": "Calendar years BP",
        "chronology_id": "chronology-a",
        "age_status": "resolved_source_age",
    }


def test_selected_boundary_is_distinct_from_captured_owner_boundary() -> None:
    samples = [
        _sample("top", 1, -52),
        _sample("middle", 3, 100),
        _sample("bottom", 10, 500),
    ]
    native = {"top": [0], "middle": [3, 2]}
    selected = scope_support(samples[:2], native)
    captured = scope_support(samples, native)
    assert selected["positive_at_bottom"] is True
    assert captured["positive_at_bottom"] is False
    assert captured["deepest_positive_sample_id"] == "middle"
    assert captured["top_sample_id"] == "top"
    assert captured["reported_count_total"] == 5
    assert captured["positive_samples"] == 1
    assert captured["reported_zero_only_samples"] == 1
    assert captured["missing_measurement_samples"] == 1
    assert captured["maximum_adjacent_depth_gap_native"] == "7"
    assert captured["age_order_status"] == "resolved_source_point_age_order"
    assert DEPTH_UNIT == "native_depth_unit_not_explicit_in_payload"


def test_native_input_order_cannot_change_sequence_boundary() -> None:
    samples = [_sample("a", 2, -1), _sample("b", 5, 200), _sample("c", 9, 500)]
    counts = {"a": [1], "c": [4]}
    assert scope_support(samples, counts) == scope_support(samples[::-1], counts)


@pytest.mark.parametrize("depth", [None, True, "NaN", "Infinity", "not a depth"])
def test_missing_invalid_or_nonfinite_depth_refuses_without_dropping_sample(
    depth: object,
) -> None:
    result = scope_support(
        [_sample("a", depth, 0), _sample("b", 2, 1)], {"a": [5], "b": [0]}
    )
    assert result["sample_count"] == 2 and result["reported_count_total"] == 5
    assert result["depth_boundary_status"] == "refused"
    assert result["positive_at_top"] is None and result["positive_at_bottom"] is None
    assert "missing_or_invalid_depth" in result["reason_codes"]


def test_duplicate_depth_and_age_reversal_are_separate_refusals() -> None:
    duplicate = scope_support([_sample("a", 1, 0), _sample("b", 1, 1)], {"a": [2]})
    assert duplicate["depth_boundary_status"] == "refused"
    assert "duplicate_depth" in duplicate["reason_codes"]
    reversal = scope_support([_sample("a", 1, 100), _sample("b", 2, -10)], {"b": [2]})
    assert reversal["depth_boundary_status"] == "resolved_native_depth_order"
    assert reversal["positive_at_bottom"] is True
    assert reversal["age_order_status"] == "refused"
    assert "age_reversal_with_depth" in reversal["reason_codes"]


def test_repeated_missing_depth_is_not_a_duplicate_finite_coordinate() -> None:
    result = scope_support(
        [_sample("a", None, 0), _sample("b", None, 1)],
        {"a": [2], "b": [0]},
    )
    assert result["reason_codes"] == "missing_or_invalid_depth"
    assert result["depth_boundary_status"] == "refused"
    assert result["positive_at_top"] is None and result["positive_at_bottom"] is None
    assert result["sample_count"] == 2
    assert result["reported_count_total"] == 2


def test_invalid_count_is_neither_missing_nor_reported_zero() -> None:
    result = scope_support(
        [_sample("a", 1, 0), _sample("b", 2, 1)], {"a": [None], "b": [0]}
    )
    assert result["invalid_measurement_samples"] == 1
    assert result["reported_zero_only_samples"] == 1
    assert result["missing_measurement_samples"] == 0
    assert result["positive_samples"] == 0
    assert result["positive_at_bottom"] is None


def test_no_reported_positive_never_becomes_a_biological_absence() -> None:
    result = scope_support([_sample("a", 1, 0)], {})
    assert result["missing_measurement_samples"] == 1
    assert result["positive_samples"] == 0
    assert result["deepest_positive_sample_id"] is None
    assert "biological_absence" not in result
    assert (
        scope_support([_sample("a", 1, 0)], {"a": []})["missing_measurement_samples"]
        == 1
    )


@pytest.mark.parametrize("invalid", [-1, True, 0.5])
def test_unvalidated_count_cannot_enter_support(invalid: Any) -> None:
    with pytest.raises(ValueError, match="validated integers"):
        scope_support([_sample("a", 1, 0)], {"a": [invalid]})


def test_unresolved_or_mixed_chronology_keeps_depth_count_evidence() -> None:
    a, b = _sample("a", 1, 0), _sample("b", 2, None)
    b.update(
        age_status="refused_missing_ambiguous_or_invalid_source_age", chronology_id=None
    )
    result = scope_support([a, b], {"a": [1], "b": [2]})
    assert result["depth_boundary_status"] == "resolved_native_depth_order"
    assert result["positive_at_top"] is True and result["positive_at_bottom"] is True
    assert result["age_order_status"] == "refused"
    assert set(result["reason_codes"].split(";")) == {
        "unresolved_source_age",
        "mixed_source_chronology_or_age_basis",
    }


def test_native_ownership_collision_is_refused() -> None:
    with pytest.raises(ValueError, match="Duplicate native identity"):
        _index([{"sample_id": "a"}, {"sample_id": "a"}], "sample_id")
    with pytest.raises(ValueError, match="nonempty"):
        scope_support([], {})
    assert _decimal("-52.5") is not None


@pytest.mark.parametrize("dirty_helper", [False, True])
def test_source_revision_guard_binds_the_consumed_count_predicate(
    monkeypatch: pytest.MonkeyPatch, dirty_helper: bool
) -> None:
    commands: list[list[str]] = []

    def run(command: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
        commands.append(command)
        if dirty_helper and "diff" in command:
            raise subprocess.CalledProcessError(1, command)
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(
        subprocess, "check_output", lambda *a, **kw: "source-revision\n"
    )
    monkeypatch.setattr(subprocess, "run", run)
    repository = Path(__file__).resolve().parents[5]
    if dirty_helper:
        with pytest.raises(subprocess.CalledProcessError):
            _revision(repository)
    else:
        assert _revision(repository) == "source-revision"
    assert len(commands) == 2
    for command in commands:
        assert command[-4:] == [
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/nordic/sequence_support.py",
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/nordic_direct_pollen.py",
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/swedish_source_use/neotoma_json.py",
            "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/production/validation.py",
        ]


@pytest.mark.parametrize("invalid", ["1__2", "1_2", "1e_2", "1e+_2", "١٢", "12,3"])
def test_malformed_decimal_depth_refuses_boundary(invalid: str) -> None:
    result = scope_support([_sample("bad", invalid, 0), _sample("good", 2, 1)], {})
    assert result["depth_boundary_status"] == "refused"
    assert result["bottom_sample_id"] is None
    assert "missing_or_invalid_depth" in result["reason_codes"]


@pytest.mark.parametrize("invalid", ["1__2", "1e_2", "1e1001", "NaN", True, None])
def test_invalid_resolved_age_does_not_pass_age_order(invalid: object) -> None:
    result = scope_support([_sample("a", 1, invalid), _sample("b", 2, 1)], {})
    assert result["depth_boundary_status"] == "resolved_native_depth_order"
    assert result["age_order_status"] == "refused"
    assert "invalid_resolved_source_age" in result["reason_codes"]


def test_decimal_exponents_and_ties_follow_represented_values() -> None:
    assert _decimal(" +1.25e+2 ") == _decimal(125)
    assert _decimal(".5") == _decimal("5e-1")
    duplicate = scope_support([_sample("a", "1.0e1", 0), _sample("b", 10, 1)], {})
    assert "duplicate_depth" in duplicate["reason_codes"]
    result = scope_support(
        [_sample("a", "1e-2", "1e2"), _sample("b", "2e-2", "2e2")], {}
    )
    assert result["depth_boundary_status"] == "resolved_native_depth_order"
    assert result["age_order_status"] == "resolved_source_point_age_order"


@pytest.mark.parametrize(
    "invalid", ["1e1001", "1e-1001", "1" * 1001, "1e" + "0" * 2048]
)
def test_out_of_domain_depth_is_refused_without_arithmetic_failure(
    invalid: str,
) -> None:
    result = scope_support([_sample("a", 0, 0), _sample("b", invalid, 1)], {})
    assert result["depth_boundary_status"] == "refused"
    assert result["maximum_adjacent_depth_gap_native"] is None
    assert "missing_or_invalid_depth" in result["reason_codes"]


def test_extreme_admitted_depth_gaps_remain_exact() -> None:
    from decimal import Decimal, localcontext

    for value in ("1e1000", "1e-1000", "1.234567890123456789012345678901"):
        with localcontext() as context:
            context.prec = 4
            context.Emax = 9
            context.Emin = -9
            result = scope_support([_sample("a", 0, 0), _sample("b", value, 1)], {})
        assert result["depth_boundary_status"] == "resolved_native_depth_order"
        assert Decimal(result["maximum_adjacent_depth_gap_native"]) == Decimal(value)


@pytest.mark.parametrize(
    "relative", [Path("cohort.json.gz"), Path("relational.json"), Path("raw.json")]
)
def test_json_snapshot_binds_hash_to_parsed_bytes_when_file_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, relative: Path
) -> None:
    import gzip
    import hashlib
    import json

    from bijux_pollenomics_dev.source_completion.nordic import sequence_support as owner

    original_read = Path.read_bytes
    body = json.dumps({"depth": 1}).encode()
    if relative.suffix == ".gz":
        body = gzip.compress(body)
    source = tmp_path / relative
    source.write_bytes(body)
    digest = hashlib.sha256(body).hexdigest()
    reads = []

    def change_after_read(path: Path) -> bytes:
        data = original_read(path)
        if path == source:
            reads.append(path)
            path.write_bytes(b'{"depth": 2}')
        return data

    monkeypatch.setattr(Path, "read_bytes", change_after_read)
    inputs: dict[str, str] = {}
    assert owner._read_json(tmp_path, relative, inputs, digest, "wrong identity") == {
        "depth": 1
    }
    assert inputs == {str(relative): digest}
    assert reads == [source]
    monkeypatch.setattr(Path, "read_bytes", original_read)
    with pytest.raises(ValueError, match="wrong identity"):
        owner._read_json(tmp_path, relative, {}, digest, "wrong identity")


def test_relational_manifest_and_parts_parse_verified_snapshots(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import hashlib
    import json

    from bijux_pollenomics_dev.source_completion.nordic import sequence_support as owner
    from bijux_pollenomics_dev.source_completion.nordic_direct_pollen import (
        RELATIONAL_BUILD,
        SOURCE_SNAPSHOT,
    )

    root = tmp_path / owner.RELATIONAL
    root.mkdir(parents=True)
    part = root / "samples.json"
    part_bytes = json.dumps({"rows": [{"depth": 1}]}).encode()
    part.write_bytes(part_bytes)
    manifest = {
        "source_snapshot_id": SOURCE_SNAPSHOT,
        "build_id": RELATIONAL_BUILD,
        "surfaces": {
            "samples": {
                "parts": [
                    {
                        "path": "samples.json",
                        "sha256": hashlib.sha256(part_bytes).hexdigest(),
                        "row_count": 1,
                    }
                ],
                "row_count": 1,
            }
        },
    }
    manifest_bytes = json.dumps(manifest).encode()
    manifest_path = root / "manifest.json"
    manifest_path.write_bytes(manifest_bytes)
    parent = {
        "neotoma_relational_sha256": {
            "manifest.json": hashlib.sha256(manifest_bytes).hexdigest()
        }
    }
    original_read = Path.read_bytes

    def replace_after_read(path: Path) -> bytes:
        body = original_read(path)
        if path in (manifest_path, part):
            path.write_bytes(b"{}")
        return body

    monkeypatch.setattr(Path, "read_bytes", replace_after_read)
    inputs: dict[str, str] = {}
    _, rows = owner._surfaces(tmp_path, parent, inputs)
    assert list(rows("samples")) == [{"depth": 1}]
    assert (
        inputs[str(owner.RELATIONAL / "manifest.json")]
        == hashlib.sha256(manifest_bytes).hexdigest()
    )
    assert (
        inputs[str(owner.RELATIONAL / "samples.json")]
        == hashlib.sha256(part_bytes).hexdigest()
    )
    with pytest.raises(ValueError, match="Relational cohort closure differs"):
        owner._surfaces(tmp_path, parent, {})


def test_cohort_lineage_uses_the_bytes_that_were_hashed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import gzip
    import hashlib
    import json

    from bijux_pollenomics_dev.source_completion.nordic import sequence_support as owner

    monkeypatch.setattr(owner, "COUNTS", {"SE": (1, 1), "DK": (1, 1)})
    nordic = tmp_path / owner.NORDIC
    swedish = tmp_path / owner.SWEDISH
    for root in (nordic, swedish):
        (root / "inputs").mkdir(parents=True)
    relative = "inputs/metadata-{}.json.gz"
    dk = gzip.compress(
        json.dumps(
            {
                "country": "DK",
                "sites": [
                    {
                        "site_id": "neotoma:site:1",
                        "candidate_sample_ids": ["neotoma:sample:10"],
                    }
                ],
                "selected_age_claim_ids": {"neotoma:sample:10": "claim"},
            }
        ).encode()
    )
    se = gzip.compress(
        json.dumps(
            {"country": "SE", "sites": [{"site_id": 2, "candidate_sample_ids": [20]}]}
        ).encode()
    )
    (nordic / relative.format("DK")).write_bytes(dk)
    (swedish / relative.format("SE")).write_bytes(se)
    parent = json.dumps(
        {
            "produced_file_sha256": {
                relative.format("DK"): hashlib.sha256(dk).hexdigest()
            }
        }
    ).encode()
    (nordic / "input-manifest.json").write_bytes(parent)
    child = json.dumps(
        {
            "parent_input_manifest_sha256": hashlib.sha256(parent).hexdigest(),
            "produced_file_sha256": {
                relative.format("SE"): hashlib.sha256(se).hexdigest()
            },
        }
    ).encode()
    (swedish / "input-manifest.json").write_bytes(child)
    original_read = Path.read_bytes
    touched: set[Path] = set()

    def replace_after_read(path: Path) -> bytes:
        body = original_read(path)
        if path in {
            nordic / "input-manifest.json",
            swedish / "input-manifest.json",
            nordic / relative.format("DK"),
            swedish / relative.format("SE"),
        }:
            touched.add(path)
            path.write_bytes(b"{}")
        return body

    monkeypatch.setattr(Path, "read_bytes", replace_after_read)
    inputs: dict[str, str] = {}
    selected, _, _ = owner._cohort(tmp_path, inputs)
    assert set(selected) == {"neotoma:sample:10", "neotoma:sample:20"}
    assert len(touched) == 4
    assert (
        inputs[str(owner.NORDIC / "input-manifest.json")]
        == hashlib.sha256(parent).hexdigest()
    )
    assert (
        inputs[str(owner.SWEDISH / "input-manifest.json")]
        == hashlib.sha256(child).hexdigest()
    )


def test_publish_swedish_raw_uses_the_verified_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import hashlib
    import json

    from bijux_pollenomics.collection.sources.neotoma.production.validation import (
        canonical_digest,
    )
    from bijux_pollenomics_dev.source_completion.nordic import sequence_support as owner

    raw = tmp_path / owner.RAW / "part-001.json"
    raw.parent.mkdir(parents=True)
    body = json.dumps({"rows": [{"site": {}}]}).encode()
    raw.write_bytes(body)
    expected = hashlib.sha256(body).hexdigest()
    manifest = json.dumps(
        {"parts": [{"filename": raw.name, "part_number": 1, "row_count": 1}]}
    ).encode()
    (raw.parent / "manifest.json").write_bytes(manifest)
    snapshot = {
        "schema": "neotoma-raw-content-identity.v1",
        "manifest_sha256": hashlib.sha256(manifest).hexdigest(),
        "parts": [{"filename": raw.name, "sha256": expected, "row_count": 1}],
    }
    monkeypatch.setattr(
        owner, "SOURCE_SNAPSHOT", f"sha256:{canonical_digest(snapshot)}"
    )
    inputs_seen: dict[str, str] = {}

    def cohort(
        _repository: Path, inputs: dict[str, str]
    ) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
        nonlocal inputs_seen
        inputs_seen = inputs
        return {}, {}, {"swedish_source_sha256": {raw.name: expected}}

    monkeypatch.setattr(owner, "_cohort", cohort)
    monkeypatch.setattr(owner, "_surfaces", lambda *_: ({}, lambda _name: iter(())))
    monkeypatch.setattr(owner, "_revision", lambda _: "revision")
    monkeypatch.setattr(
        owner, "require_absent_artifact_output", lambda _, output: output
    )
    original_read = Path.read_bytes
    reads = []

    def replace_after_read(path: Path) -> bytes:
        data = original_read(path)
        if path == raw:
            reads.append(path)
            path.write_bytes(b"{}")
        return data

    monkeypatch.setattr(Path, "read_bytes", replace_after_read)
    with pytest.raises(
        ValueError, match="Swedish source-age sample membership differs"
    ):
        owner.publish(tmp_path, tmp_path / "output")
    assert reads == [raw]
    assert inputs_seen[str(owner.RAW / raw.name)] == expected
    with pytest.raises(ValueError, match="Raw source part row count differs"):
        owner.publish(tmp_path, tmp_path / "output")


def test_native_age_payload_distinguishes_booleans_and_exact_decimals() -> None:
    from bijux_pollenomics_dev.source_completion.swedish_source_use.neotoma_json import (
        decode_neotoma_source,
        equal_native_json,
    )

    native = decode_neotoma_source('{"age":1,"bounds":{"younger":0,"older":null}}')
    equivalent = decode_neotoma_source(
        '{"age":1.0,"bounds":{"younger":0.0,"older":null}}'
    )
    assert equal_native_json(native, equivalent)
    assert not equal_native_json(native, {"age": True, "bounds": native["bounds"]})
    assert not equal_native_json(
        native, {"age": 1, "bounds": {"younger": False, "older": None}}
    )
    assert not equal_native_json(native, {"age": 1, "bounds": {"younger": 0}})
    assert not equal_native_json(
        native,
        decode_neotoma_source(
            '{"age":1.00000000000000001,"bounds":{"younger":0,"older":null}}'
        ),
    )
