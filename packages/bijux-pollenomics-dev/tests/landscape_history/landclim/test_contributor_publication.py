"""Exercise publication and readback of source-qualified contributor evidence."""

import json
from pathlib import Path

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


def test_real_source_publication_and_both_pair_readback(tmp_path):
    repository = Path.cwd()
    destination = tmp_path / "release"
    publish(repository, destination)
    receipt = json.loads((destination / "receipt.json").read_text())
    rows = pq.read_table(destination / "contributor-turnover.parquet").to_pylist()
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
    assert (
        "Historical fit participation remains unknown"
        in (destination / "source-strips.svg").read_text()
    )
    with pytest.raises(ValueError, match="new destination"):
        publish(repository, destination)


def test_real_encoder_keeps_exhaustive_change_and_partial_unknown():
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


def test_encoder_route_refuses_unavailable_zero_and_nonfinite():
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
