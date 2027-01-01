"""Conditional charcoal, forest and background compatibility controls."""

from dataclasses import replace
from fractions import Fraction as F
from typing import cast

import pytest

from bijux_pollenomics.analysis.ecology.charcoal_fire import (
    FireHistory,
    compatible_histories,
    minimum_fire,
    synthetic_sensitivity_svg,
)


def candidates() -> tuple[FireHistory, ...]:
    return (
        FireHistory(
            "no-fire",
            "synthetic-lake",
            "joint-a",
            ("sample",),
            F(1),
            (F(0),),
            (F(1, 4),),
            (F(0),),
            (F(1, 4),),
            F(1),
        ),
        FireHistory(
            "fire",
            "synthetic-lake",
            "joint-b",
            ("sample",),
            F(1),
            (F(1, 4),),
            (F(0),),
            (F(0),),
            (F(0),),
            F(1),
        ),
        FireHistory(
            "quiet-no-fire",
            "synthetic-lake",
            "joint-c",
            ("sample",),
            F(1),
            (F(0),),
            (F(1, 4),),
            (F(0),),
            (F(0),),
            F(1),
        ),
    )


def test_background_ambiguity_and_independent_control() -> None:
    options = candidates()
    pollen_only = compatible_histories(
        options,
        site="synthetic-lake",
        sample_ids=("sample",),
        pollen=((F(3, 4), F(3, 4)),),
        charcoal=(None,),
        background=(None,),
    )
    assert pollen_only == options
    before = compatible_histories(
        options,
        site="synthetic-lake",
        sample_ids=("sample",),
        pollen=((F(3, 4), F(3, 4)),),
        charcoal=((F(1, 4), F(1, 4)),),
        background=(None,),
    )
    assert before == options[:2]
    assert minimum_fire(before) == (F(0), options[0])
    after = compatible_histories(
        options,
        site="synthetic-lake",
        sample_ids=("sample",),
        pollen=((F(3, 4), F(3, 4)),),
        charcoal=((F(1, 4), F(1, 4)),),
        background=((F(0), F(0)),),
    )
    assert minimum_fire(after) == (F(1, 4), options[1])
    figure = synthetic_sensitivity_svg()
    assert "background 0: 1/4" in figure
    assert 'x="105" y="140" width="80" height="0"' in figure
    assert 'x="285" y="40" width="80" height="100"' in figure


def test_incompatible_and_invalid_evidence_are_distinct() -> None:
    options = candidates()
    incompatible = compatible_histories(
        options,
        site="synthetic-lake",
        sample_ids=("sample",),
        pollen=((F(3, 4), F(3, 4)),),
        charcoal=((F(1, 2), F(1, 2)),),
        background=(None,),
    )
    assert incompatible == ()
    assert minimum_fire(incompatible) is None
    with pytest.raises(ValueError):
        compatible_histories(
            options,
            site="synthetic-lake",
            sample_ids=("sample",),
            pollen=((F(0), F(0)),),
            charcoal=((F(2), F(1)),),
            background=(None,),
        )
    malformed = replace(options[0], identity=cast(str, []))
    with pytest.raises(ValueError, match="named"):
        compatible_histories(
            (malformed,),
            site="synthetic-lake",
            sample_ids=("sample",),
            pollen=(None,),
            charcoal=(None,),
            background=(None,),
        )
