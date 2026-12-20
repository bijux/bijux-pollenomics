"""Check conditional Gaussian and Hellinger donor arguments against the owner."""

from __future__ import annotations

from math import exp, fsum, log, sqrt

import pytest

from bijux_pollenomics.analysis.lra_validation.contracts import ValidationRefusal
from bijux_pollenomics.analysis.lra_validation.spatial.hellinger import (
    gaussian_distance_weights,
    hellinger_barycentre,
)


def test_gaussian_scale_limits_nearest_ties_and_underflow_refusal() -> None:
    """Resolve exact nearest ties and keep the implementation's refusal."""
    distances = {"first": 1.0, "second": 1.0, "far": 2.0}
    small = gaussian_distance_weights(distances, length_scale_km=0.2)
    assert small["first"] == small["second"]
    assert small["first"] == pytest.approx(0.5, abs=1e-15)
    assert 0 < small["far"] < 1e-15
    large = gaussian_distance_weights(distances, length_scale_km=100_000.0)
    assert list(large.values()) == pytest.approx([1 / 3] * 3, abs=1e-10)
    with pytest.raises(
        ValidationRefusal, match="Positive relative Gaussian weight lost"
    ):
        gaussian_distance_weights(distances, length_scale_km=0.01)


def test_remote_euclidean_projection_ties_retain_norm_factors() -> None:
    """A leading projection tie does not imply equal limiting weights."""
    # Donors (0,0), (0,2), (-1,0); target (R,0), unit scale 2.
    radius = 40.0
    distances = {
        "origin": radius,
        "parallel": sqrt(radius * radius + 4),
        "behind": radius + 1,
    }
    weights = gaussian_distance_weights(distances, length_scale_km=2.0)
    assert weights["parallel"] / weights["origin"] == pytest.approx(exp(-0.5))
    assert weights["behind"] < 0.0001
    assert weights["origin"] != pytest.approx(weights["parallel"])


def test_deleting_a_donor_preserves_root_formula_and_can_reverse_direction() -> None:
    """Deletion is normalized from the remaining roots, with no fixed sign."""
    donors = {"left": {"x": 1.0, "y": 0.0}, "right": {"x": 0.0, "y": 1.0}}
    full = hellinger_barycentre(donors, {"left": 0.5, "right": 0.5})
    without_left = hellinger_barycentre({"right": donors["right"]}, {"right": 0.5})
    without_right = hellinger_barycentre({"left": donors["left"]}, {"left": 0.5})
    assert full["x"] == pytest.approx(0.5)
    assert without_left["x"] < full["x"] < without_right["x"]
    same = {"a": {"x": 0.25, "y": 0.75}, "b": {"x": 0.25, "y": 0.75}}
    assert hellinger_barycentre(same, {"a": 0.2, "b": 0.8}) == pytest.approx(
        hellinger_barycentre({"b": same["b"]}, {"b": 0.8})
    )
    general = {
        "a": {"x": 0.25, "y": 0.75},
        "b": {"x": 0.64, "y": 0.36},
        "c": {"x": 0.04, "y": 0.96},
    }
    original_weights = {"a": 0.2, "b": 0.3, "c": 0.5}
    roots = {
        taxon: fsum(
            original_weights[key] * sqrt(row[taxon]) for key, row in general.items()
        )
        for taxon in ("x", "y")
    }
    remaining = {
        taxon: roots[taxon] - original_weights["a"] * sqrt(general["a"][taxon])
        for taxon in roots
    }
    expected = remaining["x"] ** 2 / fsum(value**2 for value in remaining.values())
    observed = hellinger_barycentre(
        {key: general[key] for key in ("b", "c")},
        {key: original_weights[key] for key in ("b", "c")},
    )
    assert observed["x"] == pytest.approx(expected)
    with pytest.raises(ValidationRefusal):
        hellinger_barycentre({}, {})


def test_fixed_positive_panel_reweighting_and_noncommutation() -> None:
    """This panel example agrees after reweighting and differs without it."""
    donors = {
        "a": {"x": 9 / 16, "y": 1 / 16, "z": 6 / 16},
        "b": {"x": 1 / 25, "y": 4 / 25, "z": 20 / 25},
    }
    weights = {"a": 0.4, "b": 0.6}
    full = hellinger_barycentre(donors, weights)
    expected = full["x"] / (full["x"] + full["y"])
    masses = {key: row["x"] + row["y"] for key, row in donors.items()}
    assert all(mass > 0 for mass in masses.values())
    panel = {
        key: {taxon: row[taxon] / masses[key] for taxon in ("x", "y")}
        for key, row in donors.items()
    }
    adjusted = {key: weights[key] * sqrt(masses[key]) for key in donors}
    assert hellinger_barycentre(panel, adjusted)["x"] == pytest.approx(expected)
    assert abs(hellinger_barycentre(panel, weights)["x"] - expected) > 0.001
    # Unequal panel masses do not make the adjustment necessary when both
    # donors have the same reclosed panel composition.
    identical_panel = {
        "a": {"x": 0.4, "y": 0.4, "z": 0.2},
        "b": {"x": 0.1, "y": 0.1, "z": 0.8},
    }
    equal_full = hellinger_barycentre(identical_panel, weights)
    equal_reclosed = {key: {"x": 0.5, "y": 0.5} for key in identical_panel}
    assert hellinger_barycentre(equal_reclosed, weights)["x"] == pytest.approx(
        equal_full["x"] / (equal_full["x"] + equal_full["y"])
    )
    with pytest.raises(ValidationRefusal):
        hellinger_barycentre({"zero": {"x": 0.0, "y": 0.0}}, {"zero": 1.0})


def test_interior_scale_exceeds_both_endpoint_limits() -> None:
    """A three-donor component is not enclosed by its two scale limits."""
    donors = {
        "near": {"x": 0.0, "y": 1.0},
        "middle": {"x": 1.0, "y": 0.0},
        "far": {"x": 0.0, "y": 1.0},
    }
    scale = 1 / sqrt(2 * log(4 / 3))
    weights = gaussian_distance_weights(
        {"near": 0.0, "middle": 1.0, "far": 2.0}, length_scale_km=scale
    )
    actual = hellinger_barycentre(donors, weights)["x"]
    assert actual == pytest.approx(36864 / 150433)
    assert actual > 1 / 5 > 0
