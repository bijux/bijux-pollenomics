"""Proxy fibers preserve common chronology and uncertain productivity."""

from dataclasses import replace
from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.ecology.grazing_proxies import (
    History,
    bound_histories,
    synthetic_sensitivity_svg,
)


def cases() -> tuple[History, ...]:
    base = {
        "site": "synthetic-lake",
        "chronology": "shared-clock",
        "initial_open": F(0),
        "retention": F(0),
        "climate": (F(0),),
        "shared_recovery": F(1),
        "charcoal_background": F(0),
    }
    return (
        History(
            "high", grazing=(F(1, 2),), fire=(F(0),), fungal_productivity=F(1), **base
        ),
        History(
            "low", grazing=(F(1, 4),), fire=(F(1, 4),), fungal_productivity=F(2), **base
        ),
        History(
            "zero", grazing=(F(0),), fire=(F(1, 2),), fungal_productivity=F(1), **base
        ),
    )


def test_joint_proxy_identification_and_nuisance_ambiguity() -> None:
    states = cases()
    observed = ((F(1, 2), F(1, 2)),)
    missing = (None,)
    vegetation = bound_histories(
        states,
        site="synthetic-lake",
        chronology="shared-clock",
        openness=observed,
        dung=missing,
        charcoal=missing,
    )
    assert vegetation is not None and (
        vegetation.grazing_min,
        vegetation.grazing_max,
    ) == (0, F(1, 2))
    fungal = bound_histories(
        states,
        site="synthetic-lake",
        chronology="shared-clock",
        openness=observed,
        dung=observed,
        charcoal=missing,
    )
    assert fungal is not None and (fungal.grazing_min, fungal.grazing_max) == (
        F(1, 4),
        F(1, 2),
    )
    known = bound_histories(
        (states[0], states[2]),
        site="synthetic-lake",
        chronology="shared-clock",
        openness=observed,
        dung=observed,
        charcoal=missing,
    )
    assert known is not None and known.grazing_min == known.grazing_max == F(1, 2)
    joint = bound_histories(
        states,
        site="synthetic-lake",
        chronology="shared-clock",
        openness=observed,
        dung=observed,
        charcoal=((F(0), F(0)),),
    )
    assert joint is not None and (
        joint.grazing_min,
        joint.fire_min,
        joint.fire_max,
    ) == (F(1, 2), 0, 0)
    assert "1/4–1/2" in synthetic_sensitivity_svg()
    assert (
        bound_histories(
            states,
            site="synthetic-lake",
            chronology="shared-clock",
            openness=observed,
            dung=observed,
            charcoal=((F(1), F(1)),),
        )
        is None
    )


def test_mismatched_support_is_refused() -> None:
    states = cases()
    with pytest.raises(ValueError, match="share"):
        bound_histories(
            (replace(states[0], chronology="other"),),
            site="synthetic-lake",
            chronology="shared-clock",
            openness=(None,),
            dung=(None,),
            charcoal=(None,),
        )
    with pytest.raises(ValueError, match="period support"):
        bound_histories(
            states,
            site="synthetic-lake",
            chronology="shared-clock",
            openness=(),
            dung=(None,),
            charcoal=(None,),
        )


def test_charcoal_background_can_preserve_grazing_fire_confounding() -> None:
    high, low, _ = cases()
    high_background = replace(high, charcoal_background=F(1, 4))
    half = ((F(1, 2), F(1, 2)),)
    quarter = ((F(1, 4), F(1, 4)),)
    joint = bound_histories(
        (high_background, low),
        site="synthetic-lake",
        chronology="shared-clock",
        openness=half,
        dung=half,
        charcoal=quarter,
    )
    assert joint is not None
    assert (joint.grazing_min, joint.grazing_max, joint.fire_min, joint.fire_max) == (
        F(1, 4),
        F(1, 2),
        F(0),
        F(1, 4),
    )
    qualified = bound_histories(
        (low,),
        site="synthetic-lake",
        chronology="shared-clock",
        openness=half,
        dung=half,
        charcoal=quarter,
    )
    assert (
        qualified is not None
        and qualified.grazing_min == qualified.grazing_max == F(1, 4)
    )
