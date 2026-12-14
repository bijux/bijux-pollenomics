"""Check point-age ordering witnesses against source and compiled Lean."""

import copy
from itertools import combinations
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.lra_validation.chronology.cross_core_order import (
    SOURCE_PATH,
    SampleOrder,
    check_order_witness,
    order_witness,
    retained_comparison,
    retained_rows,
)

ROOT = next(
    parent
    for parent in Path(__file__).resolve().parents
    if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
)


def test_retained_order_has_independent_chain_and_disjoint_reversals() -> None:
    rows = retained_rows(ROOT)
    witness = order_witness(rows)
    by_id = {row.sample: row for row in rows}
    assert len(rows) == 178
    assert len(witness["kept"]) == 140
    assert len(witness["pairs"]) == 38
    assert all(
        by_id[a].first < by_id[b].first and by_id[a].second < by_id[b].second
        for a, b in combinations(witness["kept"], 2)
    )
    endpoints = [identity for pair in witness["pairs"] for identity in pair]
    assert len(endpoints) == len(set(endpoints)) == 76
    assert all(
        by_id[a].core != by_id[b].core
        and (by_id[a].first - by_id[b].first) * (by_id[a].second - by_id[b].second) < 0
        for a, b in witness["pairs"]
    )
    cross = [(a, b) for a in rows if a.core == 0 for b in rows if b.core == 1]
    assert len(cross) == 7597
    assert sum((a.first - b.first) * (a.second - b.second) < 0 for a, b in cross) == 56


def test_mismatched_retained_source_is_refused(tmp_path: Path) -> None:
    target = tmp_path / SOURCE_PATH
    target.parent.mkdir(parents=True)
    target.write_bytes((ROOT / SOURCE_PATH).read_bytes() + b"\n")
    with pytest.raises(ValueError, match="source differs"):
        retained_rows(tmp_path)


def test_ties_and_unmet_bounds_are_refused() -> None:
    with pytest.raises(ValueError, match="tied first"):
        order_witness((SampleOrder(1, 0, 1, 1), SampleOrder(2, 1, 1, 2)))
    with pytest.raises(ValueError, match="both declared cores"):
        order_witness((SampleOrder(1, 0, 1, 1),))
    with pytest.raises(ValueError, match="bounds do not meet"):
        order_witness(
            (SampleOrder(1, 0, 1, 3), SampleOrder(2, 0, 2, 2), SampleOrder(3, 1, 3, 4))
        )


def test_compiled_order_checker_binds_retained_witness_and_rejects_mutations() -> None:
    selected = os.environ.get("BIJUX_LRA_CROSS_CORE_ORDER_CHECKER")
    if not selected:
        pytest.skip("Compiled cross-core order checker was not selected")
    checker = Path(selected)
    rows = retained_rows(ROOT)
    witness = order_witness(rows)
    result = retained_comparison(ROOT, checker)
    assert result["sample_count"] == 178
    assert result["cross_core_pair_count"] == 7597
    assert result["cross_core_reversals"] == 56
    assert (result["retained_count"], result["minimum_exclusions"]) == (140, 38)
    assert all(
        item["neotoma_age_gap_bp"] * item["legacyage_mean_gap_bp"] < 0
        for item in result["disjoint_reversals"]
    )
    assert "not a posterior chronology" in result["limitations"]
    reused = copy.deepcopy(witness)
    reused["pairs"][-1] = reused["pairs"][0]
    wrong_owner = copy.deepcopy(witness)
    left = wrong_owner["pairs"][0][0]
    next(row for row in wrong_owner["rows"] if row["sample"] == left)["core"] = 1
    tied = copy.deepcopy(witness)
    tied["rows"][0]["first"] = tied["rows"][1]["first"]
    missing = copy.deepcopy(witness)
    missing["kept"][0] = 999999999
    reversed_chain = copy.deepcopy(witness)
    reversed_chain["kept"].reverse()
    for invalid in (reused, wrong_owner, tied, missing, reversed_chain):
        assert not check_order_witness(invalid, checker)
