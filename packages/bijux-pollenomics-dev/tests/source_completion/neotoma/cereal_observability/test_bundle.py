"""Actual bundle readers preserve denominators and refuse contradictory peers."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.neotoma.cereal_observability import bundle
from bijux_pollenomics_dev.source_completion.neotoma.cereal_observability import (
    inventory as inventory_module,
)
from bijux_pollenomics_dev.source_completion.neotoma.cereal_observability import (
    windows as window_module,
)
from bijux_pollenomics_dev.source_completion.neotoma.cereal_observability.inventory import (
    build_inventory,
)
from bijux_pollenomics_dev.source_completion.pollen_count_balance import (
    source as count_source,
)
from bijux_pollenomics_dev.source_completion.swedish_recent_ages.delivery import (
    publish_bundle,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.neotoma_json import (
    decode_neotoma_source,
)

from .test_inventory import fixture


@pytest.fixture(autouse=True)
def plot_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cache = tmp_path / "artifacts/plot-cache"
    cache.mkdir(parents=True)
    monkeypatch.setenv("XDG_CACHE_HOME", str(cache))


def encoded() -> dict[str, bytes]:
    counts, vocabulary = fixture()
    inventory = build_inventory(counts, vocabulary)
    review = {
        "counts": {"denominator_constraints": counts["denominator_constraints"]},
        "windows": {"source_age_rows": [], "profile_windows": []},
        "original": {
            "status": "unavailable_independent_source_correspondence",
            "rows": [],
        },
    }
    return bundle.encode_bundle(
        inventory,
        review,
        {"repository_revision": "synthetic-fixture", "source_snapshot_id": "synthetic"},
    )


def write(tmp_path: Path, peers: dict[str, bytes]) -> tuple[Path, str]:
    (tmp_path / "artifacts").mkdir(exist_ok=True)
    target = tmp_path / "artifacts/reporting"
    publish_bundle(tmp_path, target, peers)
    return target, sha256(peers["manifest.json"]).hexdigest()


def reseal(peers: dict[str, bytes], name: str, raw: bytes) -> None:
    peers[name] = raw
    manifest = decode_neotoma_source(peers["manifest.json"])
    manifest["products_sha256"][name] = sha256(raw).hexdigest()
    peers["manifest.json"] = bundle.json_bytes(manifest)


def test_actual_reader_traces_positive_and_unavailable_effort(tmp_path: Path) -> None:
    pytest.importorskip("pyarrow")
    target, pin = write(tmp_path, encoded())
    actual = bundle.read_bundle(target, pin)
    positive = next(
        row for row in actual["rows"] if row["native_status"] == "recorded_positive"
    )
    unknown = next(
        row
        for row in actual["rows"]
        if row["native_taxon_id"] == 3926 and row["native_status"] == "unreported"
    )
    assert bundle.trace_bundle(target, pin, positive["row_id"])["native_value"] == "2"
    trace = bundle.trace_bundle(target, pin, unknown["row_id"])
    assert trace["native_value"] is None
    assert trace["observed_panel_sums_json"] == '{"NISP": "100"}'
    assert (
        trace["independent_trials"] is None and trace["detection_probability"] is None
    )
    assert actual["persistence"]["changed_sites"] is None
    assert actual["recovery"]["decision_gain_best"] is None


@pytest.mark.parametrize(
    "change",
    [
        "bytes",
        "manifest",
        "figure",
        "totals",
        "persistence",
        "privacy",
        "parquet-population",
        "fabricated-effort",
    ],
)
def test_reader_refuses_changed_or_bad_producer_peer(
    tmp_path: Path, change: str
) -> None:
    pa = pytest.importorskip("pyarrow")
    pq = pytest.importorskip("pyarrow.parquet")
    peers = encoded()
    if change == "figure":
        reseal(
            peers,
            "status-raster.svg",
            peers["status-raster.svg"].replace(
                b'data-query-slots="1"', b'data-query-slots="0"'
            ),
        )
    elif change == "totals":
        totals = decode_neotoma_source(peers["status-totals.json"])
        totals["window_totals"][0]["sample_count"] = 0
        reseal(peers, "status-totals.json", bundle.json_bytes(totals))
    elif change == "persistence":
        value = decode_neotoma_source(peers["persistence.json"])
        value["changed_sites"] = 0
        reseal(peers, "persistence.json", bundle.json_bytes(value))
    elif change in {"parquet-population", "fabricated-effort"}:
        table = pq.read_table(pa.BufferReader(peers["cereal-observability.parquet"]))
        rows = table.to_pylist()
        if change == "parquet-population":
            rows.pop()
        else:
            rows[0]["detection_probability"] = 0.0
        altered = pa.Table.from_pylist(rows, schema=table.schema)
        stream = pa.BufferOutputStream()
        pq.write_table(altered, stream, compression="zstd")
        reseal(peers, "cereal-observability.parquet", stream.getvalue().to_pybytes())
    target, pin = write(tmp_path, peers)
    if change == "bytes":
        (target / "status-raster.svg").write_bytes(b"changed")
    elif change == "manifest":
        pin = "0" * 64
    elif change == "privacy":
        (target / "detection-effort.csv").chmod(0o644)
    with pytest.raises(ValueError):
        bundle.read_bundle(target, pin)


def test_occupied_output_refuses_before_any_source_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_dev.source_completion.neotoma.cereal_observability import (
        publication,
    )

    target = tmp_path / "artifacts/reporting"
    target.mkdir()

    def forbidden(*args: object, **kwargs: object) -> object:
        raise AssertionError("source must remain unread")

    monkeypatch.setattr(count_source, "collect", forbidden)
    inputs = publication.SourcePaths(
        raw=tmp_path,
        relational=tmp_path,
        register=tmp_path,
        register_sha256="a" * 64,
        screen=tmp_path,
        authority=tmp_path,
        capture_sha256="b" * 64,
        vocabulary=tmp_path,
        original_table=tmp_path,
        original_metadata=tmp_path,
        original_metadata_sha256="c" * 64,
    )
    with pytest.raises(FileExistsError):
        publication.deliver(tmp_path, target, inputs, review_context={}, command=[])


@pytest.mark.parametrize("mutated", [False, True])
def test_fresh_orchestration_preserves_roster_and_refuses_midrun_change(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mutated: bool
) -> None:
    from types import SimpleNamespace

    from bijux_pollenomics_dev.source_completion.neotoma.cereal_observability import (
        publication,
    )
    from bijux_pollenomics_dev.source_completion.swedish_source_use.purposes import (
        CEREAL_OBSERVABILITY,
    )

    counts, vocabulary = fixture()
    register = tmp_path / "register"
    register.write_bytes(b"synthetic register")
    screen = tmp_path / "screen"
    screen.write_bytes(b"synthetic screen")
    roster = tmp_path / "roster"
    roster.write_bytes(b"synthetic concepts")
    counts.update(
        source_snapshot_id="synthetic",
        register_sha256=sha256(register.read_bytes()).hexdigest(),
        retained_screen_sha256=sha256(screen.read_bytes()).hexdigest(),
    )
    counts["source_use"].update(metadata_authorities={}, authority_input_sha256={})
    counts["counts"]["blocked_datasets"] = 0
    calls = []

    def collect(*args: Any, **kwargs: Any) -> dict[str, Any]:
        calls.append(kwargs["purpose"])
        return counts

    monkeypatch.setattr(count_source, "collect", collect)
    monkeypatch.setattr(publication, "_revision", lambda _root: "synthetic")
    monkeypatch.setattr(publication, "_owner_files", lambda _root: {})
    monkeypatch.setattr(
        inventory_module,
        "read_review_vocabulary",
        lambda *_args: (vocabulary, roster.read_bytes()),
    )
    monkeypatch.setattr(
        window_module,
        "capture_reporting_windows",
        lambda *_args, **_kwargs: SimpleNamespace(
            review={"source_age_rows": [], "profile_windows": []},
            assert_unchanged=lambda: None,
        ),
    )
    real_build = bundle.encode_bundle

    def encode(*args: Any) -> dict[str, bytes]:
        peers = real_build(*args)
        if mutated:
            register.write_bytes(b"changed source")
        return peers

    monkeypatch.setattr(bundle, "encode_bundle", encode)
    inputs = publication.SourcePaths(
        raw=tmp_path,
        relational=tmp_path,
        register=register,
        register_sha256=counts["register_sha256"],
        screen=screen,
        authority=tmp_path,
        capture_sha256="b" * 64,
        vocabulary=roster,
        original_table=tmp_path,
        original_metadata=tmp_path,
        original_metadata_sha256="c" * 64,
    )
    # The tiny source fixture has one query match rather than the pinned real
    # 2,183-row population. Exercise orchestration without waiving real inputs.
    real_inventory = inventory_module.build_inventory

    def inventory(*args: Any, **kwargs: Any) -> dict[str, Any]:
        assert kwargs.pop("expected_review_rows") == 2183
        return real_inventory(*args, **kwargs)

    monkeypatch.setattr(inventory_module, "build_inventory", inventory)
    target = tmp_path / "artifacts/reporting"
    if mutated:
        with pytest.raises(ValueError, match="changed during publication"):
            publication.deliver(
                tmp_path,
                target,
                inputs,
                review_context={},
                command=["synthetic fixture"],
            )
        assert not target.exists()
    else:
        result = publication.deliver(
            tmp_path, target, inputs, review_context={}, command=["synthetic fixture"]
        )
        assert result["samples"] == 2 and result["query_slots"] == 8
        assert bundle.read_bundle(target, result["manifest_sha256"])["rows"]
    assert calls == [CEREAL_OBSERVABILITY]


def source_review(counts: dict[str, Any]) -> dict[str, Any]:
    return {
        "counts": {"denominator_constraints": counts["denominator_constraints"]},
        "windows": {"source_age_rows": [], "profile_windows": []},
        "original": {
            "status": "unavailable_independent_source_correspondence",
            "rows": [],
        },
    }


@pytest.mark.parametrize(
    "change",
    [
        "permitted",
        "unknown",
        "original_row_index",
        "original_column",
        "reported_source_names_json",
        "reported_source_units_json",
        "observed_panel_sums_json",
    ],
)
def test_resealed_blocked_source_cannot_admit_cell_details(
    tmp_path: Path, change: str
) -> None:
    counts, vocabulary = fixture()
    counts["samples"][0]["source_use_status"] = "blocked"
    counts["observations"][0]["source_use_status"] = "blocked"
    inventory = build_inventory(counts, vocabulary)
    row = next(
        row
        for row in inventory["rows"]
        if row["sample_id"] == counts["samples"][0]["sample_id"]
        and row["native_taxon_id"] == 3926
    )
    if change == "permitted":
        row.update(
            source_use_status="permitted",
            native_status="recorded_positive",
            reporting_status="recorded_positive",
            native_value="2",
            reported_value="2",
        )
    elif change == "unknown":
        row["source_use_status"] = "granted"
    else:
        row[change] = (
            1 if change == "original_row_index" else "withheld occurrence detail"
        )
    target, pin = write(
        tmp_path,
        bundle.encode_bundle(
            inventory,
            source_review(counts),
            {"repository_revision": "synthetic-bad-producer"},
        ),
    )
    with pytest.raises(ValueError):
        bundle.read_bundle(target, pin)


@pytest.mark.parametrize(
    "field,value",
    [
        ("observed_panel_sums_json", '{"NISP":"0"}'),
        ("terrestrial_denominator_status", "admitted"),
        ("metadata_use_status", "unresolved"),
        ("age_use_status", "selected_chronology"),
        ("window_memberships_json", '[{"window":0}]'),
        ("native_value", "3"),
        ("native_reason", "invented protocol"),
    ],
)
def test_actual_trace_refuses_resealed_projection_drift(
    tmp_path: Path, field: str, value: str
) -> None:
    counts, vocabulary = fixture()
    inventory = build_inventory(counts, vocabulary)
    row = next(
        row for row in inventory["rows"] if row["native_status"] == "recorded_positive"
    )
    row[field] = value
    target, pin = write(
        tmp_path,
        bundle.encode_bundle(
            inventory,
            source_review(counts),
            {"repository_revision": "synthetic-bad-producer"},
        ),
    )
    with pytest.raises(ValueError):
        bundle.trace_bundle(target, pin, row["row_id"])


@pytest.mark.parametrize("status", ["implicit_zero", "below_limit", "not_measured"])
def test_reader_refuses_policy_states_without_retained_protocol(
    tmp_path: Path, status: str
) -> None:
    counts, vocabulary = fixture()
    inventory = build_inventory(counts, vocabulary)
    row = next(row for row in inventory["rows"] if row["native_status"] == "unreported")
    row.update(
        native_status=status,
        reporting_status=status,
        native_value="0",
        reported_value="0",
    )
    target, pin = write(
        tmp_path,
        bundle.encode_bundle(
            inventory,
            source_review(counts),
            {"repository_revision": "synthetic-bad-producer"},
        ),
    )
    with pytest.raises(ValueError):
        bundle.read_bundle(target, pin)


@pytest.mark.parametrize(
    "field,value",
    [
        ("original_status", "invented status"),
        ("original_row_index", 99),
        ("original_column", "other channel"),
        ("reported_value", "8"),
        ("reporting_status", "recorded_positive"),
    ],
)
def test_reader_binds_original_cell_and_augmented_status(
    tmp_path: Path, field: str, value: object
) -> None:
    counts, vocabulary = fixture()
    for item in [
        *counts["samples"],
        *counts["observations"],
        *counts["denominator_constraints"],
    ]:
        item["dataset_id"] = "neotoma:dataset:19913"
    original = [
        {
            "sample_id": f"neotoma:sample:{i}",
            "dataset_id": "neotoma:dataset:19913",
            "native_taxon_id": 3926,
            "original_value": 2 if i == 1 else 0,
            "native_value": 2 if i == 1 else None,
            "original_status": "explicit_positive_integer"
            if i == 1
            else "explicit_zero",
            "original_token": "2" if i == 1 else "0",
            "invalid_reason": None,
            "original_row_index": i,
        }
        for i in (1, 2)
    ]
    inventory = build_inventory(counts, vocabulary, original_rows=original)
    row = next(
        row for row in inventory["rows"] if row["reporting_status"] == "recorded_zero"
    )
    row[field] = value
    review = source_review(counts)
    review["original"] = {"rows": original}
    target, pin = write(
        tmp_path,
        bundle.encode_bundle(
            inventory, review, {"repository_revision": "synthetic-bad-producer"}
        ),
    )
    with pytest.raises(ValueError):
        bundle.read_bundle(target, pin)


def test_count_refusal_preserves_separately_permitted_source_windows(
    tmp_path: Path,
) -> None:
    counts, vocabulary = fixture()
    counts["samples"][0]["source_use_status"] = "blocked"
    counts["observations"][0]["source_use_status"] = "blocked"
    sample = counts["samples"][0]
    age = {
        **{
            key: sample[key]
            for key in (
                "sample_id",
                "dataset_id",
                "collection_unit_id",
                "site_id",
                "country_code",
            )
        },
        "chronology_id": "synthetic-source-model",
        "chronology_claim_id": "synthetic-claim",
        "window": 0,
        "status": "historical_source_point",
    }
    review = source_review(counts)
    review["windows"]["source_age_rows"] = [age]
    inventory = build_inventory(counts, vocabulary, window_review=review["windows"])
    target, pin = write(
        tmp_path,
        bundle.encode_bundle(
            inventory, review, {"repository_revision": "synthetic-independent-uses"}
        ),
    )
    readback = bundle.read_bundle(target, pin)
    row = next(
        row for row in readback["rows"] if row["sample_id"] == sample["sample_id"]
    )
    assert row["native_value"] is None and row["observed_panel_sums_json"] is None
    assert "synthetic-source-model" in row["window_memberships_json"]
    assert row["age_use_status"] == "separately_assessed_conditional_source_models"


def original_fixture() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    counts, vocabulary = fixture()
    for item in [
        *counts["samples"],
        *counts["observations"],
        *counts["denominator_constraints"],
    ]:
        item["dataset_id"] = "neotoma:dataset:19913"
    original = [
        {
            "sample_id": f"neotoma:sample:{i}",
            "dataset_id": "neotoma:dataset:19913",
            "native_taxon_id": 3926,
            "original_value": 2 if i == 1 else 0,
            "native_value": 2 if i == 1 else None,
            "original_status": "explicit_positive_integer"
            if i == 1
            else "explicit_zero",
            "original_token": "2" if i == 1 else "0",
            "invalid_reason": None,
            "original_row_index": i,
        }
        for i in (1, 2)
    ]
    inventory = build_inventory(counts, vocabulary, original_rows=original)
    review = source_review(counts)
    review["original"] = {"rows": original}
    return counts, inventory, review


@pytest.mark.parametrize(
    "change",
    [
        "constraint-duplicate",
        "original-duplicate",
        "original-omission",
        "token",
        "reason",
    ],
)
def test_reader_refuses_discarded_source_records_and_inconsistent_original_tuple(
    tmp_path: Path, change: str
) -> None:
    from copy import deepcopy

    _counts, inventory, review = original_fixture()
    peers = bundle.encode_bundle(
        inventory, review, {"repository_revision": "synthetic-original-source"}
    )
    # Change only the retained source records of an otherwise coherent bundle.
    source = decode_neotoma_source(peers["source-review.json"])
    if change == "constraint-duplicate":
        contrary = deepcopy(source["counts"]["denominator_constraints"][0])
        contrary["metadata_use_status"] = "unresolved"
        source["counts"]["denominator_constraints"].insert(0, contrary)
    elif change == "original-duplicate":
        source["original"]["rows"].insert(0, deepcopy(source["original"]["rows"][0]))
    elif change == "original-omission":
        source["original"]["rows"].pop()
    elif change == "token":
        source["original"]["rows"][1]["original_token"] = "9"
    else:
        source["original"]["rows"][1]["invalid_reason"] = "unreported"
    reseal(peers, "source-review.json", bundle.json_bytes(source))
    target, pin = write(tmp_path, peers)
    with pytest.raises(ValueError):
        bundle.read_bundle(target, pin)


def test_original_tuple_positive_and_natural_size_private_index(tmp_path: Path) -> None:
    _counts, inventory, review = original_fixture()
    target, pin = write(
        tmp_path,
        bundle.encode_bundle(
            inventory, review, {"repository_revision": "synthetic-original-source"}
        ),
    )
    actual = bundle.read_bundle(target, pin)
    assert any(row["reporting_status"] == "recorded_zero" for row in actual["rows"])
    html = (target / "index.html").read_text()
    assert 'aria-label="Natural-size status raster" tabindex="0"' in html
    assert "max-width:none" in html and "overflow:auto" in html
    assert "hollow circle" in html
