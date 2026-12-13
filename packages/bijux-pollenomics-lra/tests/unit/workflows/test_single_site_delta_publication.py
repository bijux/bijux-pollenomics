"""Conditional single-site uncertainty in the labelled publication workflow."""

from dataclasses import replace
from decimal import Decimal, localcontext
import json
from pathlib import Path
from typing import cast

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import (
    MultisiteRevealsInput,
    PublicationRevealsConfig,
    ValidationError,
    run_reveals_multisite,
)
from bijux_pollenomics_lra.models.publication import SINGLE_SITE_DELTA_PROFILE
from bijux_pollenomics_lra.models.results import MultisiteRevealsResult
from bijux_pollenomics_lra.dispersal.publication import publication_deposition


def _single(inputs: MultisiteRevealsInput) -> MultisiteRevealsInput:
    return replace(
        inputs,
        site_ids=inputs.site_ids[:1],
        counts=inputs.counts[:1],
        availability=inputs.availability[:1],
        basin_radius_m=inputs.basin_radius_m[:1],
        basin_type=inputs.basin_type[:1],
        ppe_covariance=np.array(
            [[0.04, 0.015, -0.005], [0.015, 0.09, 0.01], [-0.005, 0.01, 0.0225]]
        ),
    )


def _run(
    inputs: MultisiteRevealsInput, profile: str = SINGLE_SITE_DELTA_PROFILE
) -> MultisiteRevealsResult:
    return run_reveals_multisite(
        inputs,
        PublicationRevealsConfig("synthetic-bp-v1", profile=profile),
        bootstrap_indices={},
    )


def test_narrow_peatland_uses_resolved_survival_difference(
    publication_inputs: MultisiteRevealsInput,
) -> None:
    radius = 20.0
    extent = radius
    for _ in range(10):
        extent = float(np.nextafter(extent, np.inf))
    inputs = replace(
        _single(publication_inputs),
        counts=np.array([[[55, 45, 0]]]),
        basin_radius_m=np.array([[radius]]),
        basin_type=np.array([["peatland"]]),
        ppe=np.ones(3),
        ppe_covariance=np.zeros((3, 3)),
        fall_speed_m_s=np.array([0.03, 0.06, 0.05]),
    )
    result = run_reveals_multisite(
        inputs,
        PublicationRevealsConfig(
            "synthetic-bp-v1",
            profile=SINGLE_SITE_DELTA_PROFILE,
            regional_extent_m=extent,
        ),
        bootstrap_indices={},
    )
    with localcontext() as ctx:
        ctx.prec = 70
        inner, outer = Decimal.from_float(radius), Decimal.from_float(extent)
        rates = [
            Decimal.from_float(speed) * Decimal("75.2") / 3 for speed in (0.03, 0.06)
        ]
        expected_k = [
            (-rate * (inner.ln() / 8).exp()).exp()
            - (-rate * (outer.ln() / 8).exp()).exp()
            for rate in rates
        ]
        expected_a = (Decimal(55) / expected_k[0]) / (
            Decimal(55) / expected_k[0] + Decimal(45) / expected_k[1]
        )
    assert result.cover.iloc[0, 0] == pytest.approx(float(expected_a), rel=1e-13)
    assert result.cover.iloc[0, 0] < 0.46

    # The default literal archive expression remains separately identifiable.
    historical = publication_deposition(
        np.array([0.03, 0.06]), radius, "peatland", 3.0, extent
    )
    b = 75.2 * np.array([0.03, 0.06]) / 3.0
    literal = np.exp(-b * radius**0.125) - np.exp(-b * extent**0.125)
    np.testing.assert_array_equal(historical, literal)


def test_ordinary_peatland_and_unresolved_scale() -> None:
    speeds = np.array([0.03, 0.06])
    ordinary = publication_deposition(speeds, 20.0, "peatland", 3.0, 100_000.0)
    stable = publication_deposition(
        speeds, 20.0, "peatland", 3.0, 100_000.0, stable_peatland=True
    )
    np.testing.assert_allclose(stable, ordinary, rtol=1e-14, atol=0)
    with pytest.raises(ValidationError, match="numerically unresolved"):
        publication_deposition(
            np.array([np.nextafter(0.0, 1.0)]),
            20.0,
            "peatland",
            3.0,
            100_000.0,
            stable_peatland=True,
        )


def test_delta_matches_independent_derivatives_and_preserves_labels(
    publication_inputs: MultisiteRevealsInput,
) -> None:
    inputs = _single(publication_inputs)
    result = _run(inputs)
    n, p = inputs.counts[0, 0], inputs.ppe
    k = result.deposition[inputs.site_ids[0]].iloc[0].to_numpy()
    a = 1 / (k * p)
    weights = n * a
    cover = weights / weights.sum()
    closure = np.eye(len(n)) - cover[:, None]
    jn = closure * a[None, :] / weights.sum()
    jp = -closure * (cover / p)[None, :]

    def estimate(counts: np.ndarray, ppe: np.ndarray) -> np.ndarray:
        adjusted = counts / (k * ppe)
        return cast(np.ndarray, adjusted / adjusted.sum())

    for axis in range(len(n)):
        dn = np.zeros_like(n)
        dn[axis] = 1e-3
        dp = np.zeros_like(p)
        dp[axis] = 1e-5
        np.testing.assert_allclose(
            (estimate(n + dn, p) - estimate(n - dn, p)) / 2e-3, jn[:, axis], atol=1e-10
        )
        np.testing.assert_allclose(
            (estimate(n, p + dp) - estimate(n, p - dp)) / 2e-5, jp[:, axis], atol=1e-10
        )
    count_cov = np.diag(n) - np.outer(n, n) / n.sum()
    expected = jn @ count_cov @ jn.T + jp @ inputs.ppe_covariance @ jp.T
    np.testing.assert_allclose(result.cover.iloc[0], cover, rtol=1e-13)
    np.testing.assert_allclose(
        result.standard_error.iloc[0], np.sqrt(np.diag(expected)), rtol=1e-12
    )
    assert list(result.cover.columns) == list(inputs.taxon_ids)
    assert result.manifest.compatibility_mode == SINGLE_SITE_DELTA_PROFILE
    assert result.manifest.algorithm == "REVEALS-single-site-delta"
    assert (
        "all declared taxa measured including zero counts"
        in result.manifest.parameters["single_site_uncertainty_assumptions"]
    )


def test_permutation_and_correlated_ppe_change_uncertainty(
    publication_inputs: MultisiteRevealsInput,
) -> None:
    inputs = _single(publication_inputs)
    original = _run(inputs)
    perm = np.array([2, 0, 1])
    reordered = replace(
        inputs,
        taxon_ids=tuple(inputs.taxon_ids[i] for i in perm),
        counts=inputs.counts[:, :, perm],
        ppe=inputs.ppe[perm],
        ppe_covariance=inputs.ppe_covariance[np.ix_(perm, perm)],
        fall_speed_m_s=inputs.fall_speed_m_s[perm],
    )
    alternate = _run(reordered)
    np.testing.assert_allclose(
        alternate.standard_error.loc[:, list(inputs.taxon_ids)],
        original.standard_error,
        rtol=1e-12,
    )
    uncorrelated = _run(
        replace(inputs, ppe_covariance=np.diag(np.diag(inputs.ppe_covariance)))
    )
    assert not np.allclose(original.standard_error, uncorrelated.standard_error)
    historical = _run(inputs, "landclimii-2016-release-source-v1")
    np.testing.assert_allclose(
        historical.standard_error.iloc[0],
        [0.06470575486065402, 0.10345453306800757, 0.08613797670645208],
        rtol=1e-12,
    )
    np.testing.assert_allclose(
        original.standard_error.iloc[0],
        [0.04378317217715988, 0.036376085630643006, 0.040664927132206916],
        rtol=1e-12,
    )


def test_single_taxon_support_has_zero_uncertainty(
    publication_inputs: MultisiteRevealsInput,
) -> None:
    inputs = _single(publication_inputs)
    inputs = replace(
        inputs, counts=np.array([[[100.0, 0.0, 0.0]]]), ppe_covariance=np.zeros((3, 3))
    )
    np.testing.assert_allclose(_run(inputs).standard_error.iloc[0], 0, atol=1e-15)


def test_delta_refuses_multi_site_bins(
    publication_inputs: MultisiteRevealsInput,
) -> None:
    with pytest.raises(ValidationError, match="at most one site"):
        run_reveals_multisite(
            publication_inputs,
            PublicationRevealsConfig(
                "synthetic-bp-v1", profile=SINGLE_SITE_DELTA_PROFILE
            ),
            bootstrap_indices={},
        )


def test_bundle_preserves_profile_and_labelled_standard_errors(
    publication_inputs: MultisiteRevealsInput, tmp_path: Path
) -> None:
    result = _run(_single(publication_inputs))
    destination = result.write(tmp_path / "delta")
    manifest = json.loads((destination / "run-manifest.json").read_text())
    assert manifest["compatibility_mode"] == SINGLE_SITE_DELTA_PROFILE
    assert manifest["parameters"]["bootstrap_replicates"] == 0
    assert manifest["parameters"]["bootstrap_sampling"] == "none_single_site_profile"
    assert manifest["parameters"]["regional_cover_draws"] == "none_single_site_profile"
    saved = pd.read_csv(destination / "regional-standard-error.csv", index_col="bin_id")
    np.testing.assert_allclose(saved, result.standard_error)
    assert list(saved.columns) == list(result.standard_error.columns)
