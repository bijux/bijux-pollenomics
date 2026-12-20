"""Source-profile comparison uses explicit physical and uncertainty premises."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.reveals_profile_comparison import (
    comparison,
)
from bijux_pollenomics_lra.api import MultisiteRevealsInput, ValidationError


def inputs() -> MultisiteRevealsInput:
    """Provide a synthetic bin with distinct basin geometries."""
    return MultisiteRevealsInput(
        site_ids=("site-a", "site-b"),
        bin_ids=("recent",),
        taxon_ids=("A", "B", "C"),
        counts=np.array([[[100, 200, 300]], [[300, 200, 100]]]),
        availability=np.ones((2, 1), dtype=bool),
        basin_radius_m=np.array([[25.0], [100.0]]),
        basin_type=np.array([["peatland"], ["lake"]]),
        bin_bounds_bp=np.array([[0.0, 100.0]]),
        ppe=np.array([1.0, 2.0, 3.0]),
        ppe_covariance=np.diag([0.01, 0.04, 0.09]),
        fall_speed_m_s=np.array([0.02, 0.03, 0.04]),
    )


def test_one_site_point_agrees_but_uncertainty_is_distinct() -> None:
    """The named methods need not report the same uncertainty."""
    x = inputs()
    x = replace(
        x,
        site_ids=(x.site_ids[0],),
        counts=x.counts[:1],
        availability=x.availability[:1],
        basin_radius_m=x.basin_radius_m[:1],
        basin_type=x.basin_type[:1],
    )
    result = comparison.compare_profiles(
        x,
        {"site-a": "physical-a"},
        {},
        time_bin_profile="synthetic",
        draw_law="source_site_bootstrap_fixed_ppe",
    )
    np.testing.assert_allclose(
        result.source_cover, result.delta_site_cover[0], rtol=0, atol=1e-12
    )
    assert not np.allclose(
        result.source_standard_error,
        result.delta_site_standard_error[0],
        rtol=0,
        atol=1e-12,
    )


def test_unequal_sites_have_distinct_conditional_estimands() -> None:
    """Source bootstrap is not an equal-site mean of closed delta results."""
    draws = {"recent": np.tile([[0, 0], [0, 1], [1, 0], [1, 1]], (250, 1))}
    result = comparison.compare_profiles(
        inputs(),
        {"site-a": "a", "site-b": "b"},
        draws,
        time_bin_profile="synthetic",
        draw_law="source_site_bootstrap_fixed_ppe",
    )
    assert not np.allclose(
        result.source_cover, result.equal_site_mean_diagnostic, rtol=0, atol=1e-12
    )
    assert result.site_ids == ("site-a", "site-b")
    assert result.declared_draw_law == "source_site_bootstrap_fixed_ppe"
    assert result.time_bin_profile == "synthetic"
    assert result.source_input_identities and len(result.delta_input_identities) == 2
    assert len(result.delta_site_standard_error) == 2


def test_alias_or_missing_roster_refuses_before_engine(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A declared shared physical source cannot become two independent sites."""

    def never(*args: object, **kwargs: object) -> None:
        raise AssertionError("engine was called")

    monkeypatch.setattr(comparison, "run_reveals_multisite", never)
    for groups in (
        {"site-a": "same", "site-b": "same"},
        {"site-a": "a"},
        {"site-a": " a", "site-b": "a"},
    ):
        with pytest.raises(ValueError):
            comparison.compare_profiles(
                inputs(),
                groups,
                {},
                time_bin_profile="synthetic",
                draw_law="source_site_bootstrap_fixed_ppe",
            )


def test_unsupported_draw_law_and_invalid_draws_refuse() -> None:
    """A mislabeled uncertainty law or incomplete supplied indices is refused."""
    groups = {"site-a": "a", "site-b": "b"}
    with pytest.raises(ValueError, match="draw law"):
        comparison.compare_profiles(
            inputs(),
            groups,
            {},
            time_bin_profile="synthetic",
            draw_law="independent_ppe",
        )
    with pytest.raises(ValidationError):
        comparison.compare_profiles(
            inputs(),
            groups,
            {"recent": np.array([[0, 1]])},
            time_bin_profile="synthetic",
            draw_law="source_site_bootstrap_fixed_ppe",
        )


def test_omitted_draw_law_is_not_inferred() -> None:
    """The caller must explicitly declare the site-bootstrap premise."""
    with pytest.raises(TypeError, match="draw_law"):
        comparison.compare_profiles(  # type: ignore[call-arg]
            inputs(), {"site-a": "a", "site-b": "b"}, {}, time_bin_profile="synthetic"
        )


def test_source_draw_and_across_draw_weights_are_distinct() -> None:
    """Each draw uses adjusted masses; the reported mean accumulates Qa."""
    from bijux_pollenomics_lra.reconstruction.publication import (
        bootstrap_cover_variance_with_draws,
    )

    counts = np.array([[9.0, 1.0], [1.0, 9.0]])
    deposition = np.array([[1.0, 2.0], [4.0, 1.0]])
    ppe = np.array([1.0, 3.0])
    draws = np.tile([[0, 0], [1, 1]], (500, 1))
    mean, _, closed = bootstrap_cover_variance_with_draws(
        counts, deposition, ppe, draws
    )
    adjusted = counts / deposition / ppe
    site_mass = adjusted.sum(axis=1)
    site_cover = adjusted / site_mass[:, None]
    for row, draw in zip(closed, draws, strict=True):
        expected = (site_cover[draw] * site_mass[draw, None]).sum(axis=0) / site_mass[
            draw
        ].sum()
        np.testing.assert_allclose(row, expected, rtol=1e-13, atol=1e-13)
    assert not np.allclose(mean, closed.mean(axis=0), rtol=1e-13, atol=1e-13)
