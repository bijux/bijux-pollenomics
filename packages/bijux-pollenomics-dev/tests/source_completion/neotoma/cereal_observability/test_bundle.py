"""Actual bundle readers preserve denominators and refuse contradictory peers."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path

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
    from typing import Any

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
