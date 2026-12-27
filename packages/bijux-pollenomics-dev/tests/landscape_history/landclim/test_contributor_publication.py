"""Exercise publication and readback of source-qualified contributor evidence."""

import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.contributors.publication import (
    _encode_products,
    publish,
)
from bijux_pollenomics_dev.landscape_history.landclim.contributors.records import (
    Membership,
    Sequence,
    build_rows,
)

pa = pytest.importorskip("pyarrow")
pq = pytest.importorskip("pyarrow.parquet")


def test_real_source_publication_and_both_pair_readback(tmp_path: Path) -> None:
    repository = Path.cwd()
    destination = tmp_path / "release"
    publish(repository, destination)
    receipt = json.loads((destination / "receipt.json").read_text())
    table = pq.read_table(destination / "contributor-turnover.parquet")
    assert table.schema.field("confirmed_membership_changed").type == pa.bool_()
    rows = table.to_pylist()
    assert receipt["grid_windows"] == len(rows) == 650
    assert receipt["comparison_metric_rows"] == 104
    assert len({r["grid_id"] for r in rows}) == 26
    comparisons = [r for r in rows if r.get("source_OL_comparison_status") is not None]
    assert len(comparisons) == 52
    assert sum(r["source_OL_change_pp"] is None for r in comparisons) == 4
    assert all(r["confirmed_membership_changed"] is None for r in rows)
    assert all(r["outside_roster"] == "unknown" for r in rows)
    source_ids = {
        item["source_id"] for row in rows for item in json.loads(row["workbook_roster"])
    }
    assert len(source_ids) == 78
    assert "grid-window (years BP)" in (destination / "source-strips.svg").read_text()
    assert (
        "Historical fit participation remains unknown"
        in (destination / "source-strips.svg").read_text()
    )
    with pytest.raises(ValueError, match="new destination"):
        publish(repository, destination)


def test_real_encoder_keeps_exhaustive_change_and_partial_unknown() -> None:
    headers = b"grid_id,younger_bp,older_bp,quality,status,source_OL,source_AL\n"
    cells = headers + b"1,0,100,high,eligible,0,0\n1,100,350,high,eligible,2,1\n"
    seq = (
        Sequence("a", "A", "Sweden", "1", "1", {"0-100": "L", "100-350": "-"}),
        Sequence("b", "B", "Norway", "1", "1", {"0-100": "-", "100-350": "B"}),
    )
    known = {
        ("1", "0-100"): Membership(frozenset({"a"}), True),
        ("1", "100-350"): Membership(frozenset({"b"}), True),
    }
    encoded = _encode_products(build_rows(cells, seq, known))
    rows = pq.read_table(
        pa.BufferReader(encoded["contributor-turnover.parquet"])
    ).to_pylist()
    assert all(r["confirmed_membership_changed"] for r in rows)
    assert rows[0]["source_OL_percent"] == 0.0
    known[("1", "100-350")] = Membership(frozenset({"b"}), False)
    encoded = _encode_products(build_rows(cells, seq, known))
    rows = pq.read_table(
        pa.BufferReader(encoded["contributor-turnover.parquet"])
    ).to_pylist()
    assert all(r["confirmed_membership_changed"] is None for r in rows)
    assert (
        b"Historical fit participation remains unknown" in encoded["source-strips.svg"]
    )


def test_encoder_route_refuses_unavailable_zero_and_nonfinite() -> None:
    seq = (Sequence("a", "A", "Sweden", "1", "1", {"0-100": "L", "100-350": "-"}),)
    for row in (b"1,0,100,high,no_data,0,0\n", b"1,0,100,high,eligible,NaN,3\n"):
        with pytest.raises(ValueError):
            _encode_products(
                build_rows(
                    b"grid_id,younger_bp,older_bp,quality,status,source_OL,source_AL\n"
                    + row,
                    seq,
                )
            )


def test_encoder_retains_columns_missing_from_first_row() -> None:
    first = {
        "grid_id": "1",
        "younger_bp": 0,
        "older_bp": 100,
        "workbook_roster": [],
        "candidate": [],
        "unknown": [],
    }
    second = {**first, "grid_id": "2", "source_OL_change_pp": 3.0}
    encoded = _encode_products([first, second])
    rows = pq.read_table(
        pa.BufferReader(encoded["contributor-turnover.parquet"])
    ).to_pylist()
    assert rows[0]["source_OL_change_pp"] is None
    assert rows[1]["source_OL_change_pp"] == 3.0


def test_source_change_before_receipt_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import bijux_pollenomics.core.filesystem as filesystem

    original = filesystem.read_regular_file
    calls = 0

    def changing_read(path: Path, **kwargs: Any) -> bytes:
        nonlocal calls
        result = original(path, **kwargs)
        if path.name == "landclim_ii_site_metadata.xlsx":
            calls += 1
            if calls >= 3:
                return result + b"changed"
        return result

    monkeypatch.setattr(filesystem, "read_regular_file", changing_read)
    destination = tmp_path / "changed-source"
    with pytest.raises(ValueError, match="before receipt"):
        publish(Path.cwd(), destination)
    assert not (destination / "receipt.json").exists()


def test_resealed_derived_receipt_cannot_replace_raw_grid_source() -> None:
    import csv
    import hashlib
    from io import StringIO

    from bijux_pollenomics_dev.landscape_history.landclim.contributors.publication import (
        GRID,
        HISTORIES,
        INPUTS,
        WORKBOOK,
        validate_native_cells,
        validate_sources,
    )
    from bijux_pollenomics_dev.landscape_history.landclim.contributors.records import (
        workbook_sequences,
    )

    root = Path.cwd()
    captured = {name: (root / name).read_bytes() for name in INPUTS}
    grid = list(csv.DictReader(StringIO(captured[GRID].decode())))
    victim = next(
        r for r in grid if r["grid_id"] == "1030" and r["younger_bp"] == "1200"
    )
    changed = float(victim["source_OL"]) / 2
    victim["source_OL"] = str(changed)
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=grid[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(grid)
    captured[GRID] = stream.getvalue().encode()
    receipt = json.loads(captured[HISTORIES])
    native = next(r for r in receipt["histories"]["1030"] if r["younger_bp"] == 1200)
    native["source_OL"] = changed
    receipt["source_identity"][GRID] = hashlib.sha256(captured[GRID]).hexdigest()
    captured[HISTORIES] = json.dumps(receipt).encode()
    rows = build_rows(captured[GRID], workbook_sequences(captured[WORKBOOK]))
    assert validate_sources(captured, rows) == 104
    with pytest.raises(ValueError, match="raw-source owner"):
        validate_native_cells(root, rows)


def test_publisher_refuses_peer_modified_before_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.core.filesystem.owned_writes import OwnedTreeWriter

    original = OwnedTreeWriter.write_bytes

    def substitute(writer: Any, name: str, data: bytes) -> None:
        if name == "receipt.json":
            (writer.root / "source-strips.svg").write_bytes(b"modified")
        return original(writer, name, data)

    monkeypatch.setattr(OwnedTreeWriter, "write_bytes", substitute)
    with pytest.raises(ValueError, match="identity changed|authored bytes"):
        publish(Path.cwd(), tmp_path / "modified-peer")


def test_foreign_callable_replacing_both_aliases_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_dev.landscape_history.landclim.contributors import (
        publication,
        records,
    )

    original = records.workbook_sequences

    def substituted(payload: bytes) -> Any:
        return original(payload)

    monkeypatch.setattr(records, "workbook_sequences", substituted)
    monkeypatch.setattr(publication, "workbook_sequences", substituted)
    with pytest.raises(ValueError, match="foreign owner"):
        publish(Path.cwd(), tmp_path / "foreign-owner")


def test_replaced_callable_code_before_receipt_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.core.filesystem.owned_writes import OwnedTreeWriter
    from bijux_pollenomics_dev.landscape_history.landclim.contributors import records

    original_writer = OwnedTreeWriter.write_bytes
    original_code = records.workbook_sequences.__code__

    def replacement(payload: bytes) -> tuple[()]:
        return ()

    def substitute(writer: Any, name: str, data: bytes) -> None:
        if name == "source-strips.svg":
            records.workbook_sequences.__code__ = replacement.__code__
        return original_writer(writer, name, data)

    monkeypatch.setattr(OwnedTreeWriter, "write_bytes", substitute)
    try:
        with pytest.raises(ValueError, match="foreign owner"):
            publish(Path.cwd(), tmp_path / "changed-code")
    finally:
        records.workbook_sequences.__code__ = original_code


def test_replaced_own_helper_code_with_same_filename_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.core.filesystem.owned_writes import OwnedTreeWriter
    from bijux_pollenomics_dev.landscape_history.landclim.contributors import (
        publication,
    )

    original_writer = OwnedTreeWriter.write_bytes
    original_code = publication._figure.__code__
    namespace: dict[str, Any] = {}
    exec(
        compile(
            "def replacement(rows):\n    return b'changed'\n",
            original_code.co_filename,
            "exec",
        ),
        namespace,
    )

    def substitute(writer: Any, name: str, data: bytes) -> None:
        if name == "source-strips.svg":
            publication._figure.__code__ = namespace["replacement"].__code__
        return original_writer(writer, name, data)

    monkeypatch.setattr(OwnedTreeWriter, "write_bytes", substitute)
    try:
        with pytest.raises(
            ValueError, match="Publication callable has a foreign owner"
        ):
            publish(Path.cwd(), tmp_path / "changed-own-code")
    finally:
        publication._figure.__code__ = original_code
