"""Check exact grouping against a retained source and the REVEALS consumer."""

import csv
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.rounding_correspondence import (
    PINS,
    ROOT,
    inspect,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.grouped_response import (
    grouped_correction,
)
from bijux_pollenomics_lra.reconstruction.regional import reveals_cover

REPOSITORY = Path(__file__).resolve().parents[6]


def test_equal_heterogeneous_and_zero_constituents() -> None:
    equal = grouped_correction((F(2), F(0)), (F(3), F(3)), (0, 1), F(3))
    assert equal.constituent_mass == equal.fixed_group_mass == F(2, 3)
    assert equal.effective_denominator == 3
    assert equal.fixed_preserves_every_composition
    # A zero constituent can hide a response mismatch for this composition.
    accidental = grouped_correction((F(2), F(0)), (F(3), F(6)), (0, 1), F(3))
    assert accidental.constituent_mass == accidental.fixed_group_mass
    assert not accidental.fixed_preserves_every_composition
    changed = grouped_correction((F(2), F(1)), (F(3), F(6)), (0, 1), F(3))
    assert changed.constituent_mass == F(5, 6)
    assert changed.fixed_group_mass == 1
    assert changed.effective_denominator == F(18, 5)
    assert F(3) / changed.effective_denominator == changed.constituent_mass


@pytest.mark.parametrize("counts", [(F(1), F(0)), (F(0), F(1))])
def test_one_hot_members_prove_fixed_response_necessity(counts: tuple[F, F]) -> None:
    equal = grouped_correction(counts, (F(3), F(3)), (0, 1), F(3))
    assert equal.constituent_mass == equal.fixed_group_mass
    differing = grouped_correction(counts, (F(3), F(6)), (0, 1), F(3))
    assert (differing.constituent_mass == differing.fixed_group_mass) == (
        counts[0] == 1
    )
    assert not differing.fixed_preserves_every_composition


@pytest.mark.parametrize("members", [(), (0, 0), (0, 2), (-1,), (True,)])
def test_unsupported_group_membership_refused(members: tuple[int, ...]) -> None:
    with pytest.raises(ValueError, match="membership"):
        grouped_correction((F(1), F(1)), (F(1), F(2)), members, F(1))


def test_zero_group_and_nonpositive_response_refused() -> None:
    with pytest.raises(ValueError, match="positive group count"):
        grouped_correction((F(0), F(1)), (F(1), F(2)), (0,), F(1))
    with pytest.raises(ValueError, match="responses positive"):
        grouped_correction((F(1), F(1)), (F(1), F(0)), (0,), F(1))
    with pytest.raises(ValueError, match="responses positive"):
        grouped_correction((F(-1), F(1)), (F(1), F(2)), (0,), F(1))
    with pytest.raises(ValueError, match="responses positive"):
        grouped_correction((F(1), F(1)), (F(1), F(2)), (0,), F(0))


def test_retained_bokesjon_hypothetical_group_and_consumer() -> None:
    # inspect() authenticates the retained request, factors and output and axes.
    observed = inspect(REPOSITORY)
    base = REPOSITORY / ROOT
    raw = {name: (base / name).read_bytes() for name in PINS}
    assert all(
        hashlib.sha256(raw[name]).hexdigest() == pin for name, pin in PINS.items()
    )
    request = json.loads(raw["request.json"])
    counts = request["regional"]["samples"][0]["counts"]
    ppe = [float(row["ppe"]) for row in request["parameters"]]
    factors = [
        float(row["K"])
        for row in csv.DictReader(
            raw["numerical/deposition_factors.csv"].decode().splitlines()
        )
    ]
    assert request["taxa"] == ["Betula", "Fraxinus", "Ulmus"]
    assert counts == [355, 9, 11]
    responses = tuple(
        F.from_float(p) * F.from_float(k) for p, k in zip(ppe, factors, strict=True)
    )
    exact_counts = tuple(F(value) for value in counts)
    # This is a counterfactual mathematical group, not an admitted taxon mapping.
    result = grouped_correction(exact_counts, responses, (0, 1), responses[0])
    assert result.fixed_group_mass != result.constituent_mass
    assert not result.fixed_preserves_every_composition
    assert float(result.constituent_mass) == pytest.approx(264.08, abs=0.005)
    assert float(result.fixed_group_mass) == pytest.approx(242.05, abs=0.005)
    assert float(result.effective_denominator) == pytest.approx(1.37835, abs=0.000005)
    original = reveals_cover(counts, ppe, factors, round_digits=None)
    grouped = reveals_cover(
        [sum(counts[:2]), counts[2]],
        [float(result.effective_denominator), ppe[2]],
        [1.0, factors[2]],
        round_digits=None,
    )
    wrong = reveals_cover(
        [sum(counts[:2]), counts[2]],
        [float(responses[0]), ppe[2]],
        [1.0, factors[2]],
        round_digits=None,
    )
    np.testing.assert_allclose(grouped[0], sum(original[:2]), atol=1e-12, rtol=0)
    assert abs(wrong[0] - sum(original[:2])) > 0.01
    assert sum(original[:2]) == pytest.approx(87.79, abs=0.005)
    assert wrong[0] == pytest.approx(86.82, abs=0.005)
    assert len(observed) == 3
    assert all((base / name).read_bytes() == value for name, value in raw.items())
