"""Checked maximum-chain membership concerns represented source bands."""

from __future__ import annotations

from fractions import Fraction
import itertools
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.lra_validation.chronology import band_membership
from bijux_pollenomics_dev.lra_validation.chronology.band_membership import (
    maximum_membership_witnesses,
    retained_membership,
)
from bijux_pollenomics_dev.lra_validation.depth_chronology import (
    Band,
    OrderCertificate,
    check_order_certificate,
    order_certificate,
)

ROOT = Path(__file__).resolve().parents[5]


def _bands(bounds: tuple[tuple[int, int], ...]) -> tuple[Band, ...]:
    return tuple(
        Band(str(i), f"claim:{i}", Fraction(i), a, b) for i, (a, b) in enumerate(bounds)
    )


def test_proposals_match_exhaustive_small_chains() -> None:
    intervals = tuple((a, b) for a in range(3) for b in range(a, 3))
    for bounds in itertools.product(intervals, repeat=3):
        bands = _bands(bounds)
        chains = [
            chain
            for size in range(1, len(bands) + 1)
            for chain in itertools.combinations(range(len(bands)), size)
            if all(
                bands[a].upper < bands[b].lower for a, b in itertools.pairwise(chain)
            )
        ]
        best = max(map(len, chains))
        if not order_certificate(bands).optimality_proved:
            with pytest.raises(ValueError, match="bounds do not meet"):
                maximum_membership_witnesses(bands)
            continue
        maximum = [chain for chain in chains if len(chain) == best]
        proposals = maximum_membership_witnesses(bands)
        for i, path in enumerate(proposals):
            assert (path is not None) == any(i in chain for chain in maximum)
            if path is not None:
                assert i in path and path in maximum


def test_compiled_membership_witnesses_bind_retained_chains(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = os.environ.get("BIJUX_LRA_DEPTH_ORDER_CHECKER")
    if selected is None:
        pytest.skip("Compiled depth-order checker was not selected")
    checker = Path(selected)
    checked: list[bool] = []

    def record_check(
        bands: tuple[Band, ...], certificate: OrderCertificate, executable: Path
    ) -> bool:
        accepted = check_order_certificate(bands, certificate, executable)
        checked.append(accepted)
        return accepted

    monkeypatch.setattr(band_membership, "check_order_certificate", record_check)
    for site in ("neotoma:site:12", "neotoma:site:3009"):
        checked.clear()
        result = retained_membership(ROOT, site, checker)
        assert checked and all(checked)
        assert result["samples"]
        assert any(
            row["membership"] == "checked_in_some_maximum" for row in result["samples"]
        )
        for row in result["samples"]:
            if row["membership"] == "checked_in_some_maximum":
                assert row["sample_id"] in row["witness_sample_ids"]
                assert len(row["witness_sample_ids"]) == result["maximum_chain_length"]
            else:
                assert row["membership"] == "unresolved"
                assert row["witness_sample_ids"] is None
    bands = _bands(((0, 0), (2, 2), (4, 4)))
    whole = order_certificate(bands)
    assert check_order_certificate(bands, whole, checker)
    assert not check_order_certificate(
        bands, OrderCertificate((0, 2), whole.hitting_ticks, True), checker
    )
    assert not check_order_certificate(
        bands, OrderCertificate((0, 0, 2), whole.hitting_ticks, True), checker
    )
