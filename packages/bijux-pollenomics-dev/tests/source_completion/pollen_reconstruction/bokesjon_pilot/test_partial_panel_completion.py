"""Distinguish a source-bound selected panel from hypothetical whole support."""

import csv
from fractions import Fraction
import hashlib
import json
from math import lcm
from pathlib import Path

import numpy as np
import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.rounding_correspondence import (
    PINS,
    ROOT,
    inspect,
)
from bijux_pollenomics_lra.reconstruction.regional import reveals_cover


def test_hypothetical_omitted_response_changes_whole_panel_share() -> None:
    root = Path.cwd()
    base = root / ROOT
    initial = {name: (base / name).read_bytes() for name in PINS}
    assert all(
        hashlib.sha256(initial[name]).hexdigest() == pin for name, pin in PINS.items()
    )
    request = json.loads(initial["request.json"])
    taxa = request["taxa"]
    counts = request["regional"]["samples"][0]["counts"]
    ppe = [float(row["ppe"]) for row in request["parameters"]]
    factors = [
        float(row["K"])
        for row in csv.DictReader(
            initial["numerical/deposition_factors.csv"].decode().splitlines()
        )
    ]
    assert taxa == ["Betula", "Fraxinus", "Ulmus"]
    assert counts == [355, 9, 11]
    baseline = inspect(root)
    selected_exact = [row["ideal_percent"] / 100 for row in baseline]
    weighted = [
        Fraction(count) / (Fraction.from_float(alpha) * Fraction.from_float(k))
        for count, alpha, k in zip(counts, ppe, factors, strict=True)
    ]
    selected_total = sum(weighted, Fraction())
    assert selected_total > 0

    # Hypothetical disjoint omitted class: neither its count nor its response
    # is inferred from native unresolved categories or measured vegetation.
    omitted_count = 100
    shares: list[Fraction] = []
    for omitted_factor in (Fraction(1), Fraction(10)):
        omitted_weight = Fraction(omitted_count) / omitted_factor
        whole = selected_total + omitted_weight
        selected_share = selected_total / whole
        shares.append(selected_share)
        assert selected_share != Fraction(sum(counts), sum(counts) + omitted_count)
        assert [
            weight / whole / selected_share for weight in weighted
        ] == selected_exact
        actual = reveals_cover(
            counts + [omitted_count],
            ppe + [1.0],
            factors + [float(omitted_factor)],
            round_digits=None,
        )
        assert actual[:3].sum() / 100 == pytest.approx(float(selected_share), abs=1e-14)
        np.testing.assert_allclose(
            actual[:3] / actual[:3].sum(),
            [float(x) for x in selected_exact],
            rtol=0,
            atol=1e-14,
        )
    assert shares[0] < shares[1]
    assert [round(float(share) * 100, 2) for share in shares] == [75.05, 96.78]
    # Scale the represented-input rational weights to natural numbers, matching
    # the theorem's positive selected and ordered omitted-weight premises.
    weights = (selected_total, Fraction(100), Fraction(10))
    scale = lcm(*(value.denominator for value in weights))
    s, larger, smaller = (int(value * scale) for value in weights)
    assert s > 0 and 0 < smaller < larger
    assert s * (s + smaller) < s * (s + larger)
    assert all((base / name).read_bytes() == raw for name, raw in initial.items())


def test_empty_and_nonpositive_omitted_factor_refuse() -> None:
    with pytest.raises(ValueError, match="Pollen total must be positive"):
        reveals_cover([0, 0], [1, 1], [1, 1], round_digits=None)
    with pytest.raises(ValueError):
        reveals_cover([1, 1], [1, 1], [1, 0], round_digits=None)


def test_changed_retained_source_is_refused(tmp_path: Path) -> None:
    original = Path.cwd() / ROOT
    copied = tmp_path / ROOT
    for name in PINS:
        target = copied / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((original / name).read_bytes())
    request = copied / "request.json"
    changed = json.loads(request.read_bytes())
    changed["regional"]["samples"][0]["counts"][0] += 1
    request.write_text(json.dumps(changed))
    with pytest.raises(ValueError, match="source identity"):
        inspect(tmp_path)
