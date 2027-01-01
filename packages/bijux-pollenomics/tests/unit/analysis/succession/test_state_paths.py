"""Synthetic path ambiguity, extra state observation and timing alternatives."""

from fractions import Fraction as F
from typing import cast

import pytest

from bijux_pollenomics.analysis.succession.state_paths import compatible_paths


def model() -> tuple[
    tuple[str, ...],
    tuple[str, ...],
    tuple[F, ...],
    tuple[tuple[F, ...], ...],
    tuple[tuple[F, ...], ...],
]:
    return (
        ("start", "forest", "grass", "end"),
        ("start", "forest", "grass", "end"),
        (F(1), F(0), F(0), F(0)),
        (
            (F(0), F(1, 2), F(1, 2), F(0)),
            (F(0), F(0), F(0), F(1)),
            (F(0), F(0), F(0), F(1)),
            (F(0), F(0), F(0), F(1)),
        ),
        tuple(tuple(F(int(i == j)) for j in range(4)) for i in range(4)),
    )


def test_endpoints_hide_distinct_intermediate_paths() -> None:
    paths = compatible_paths(*model(), 3, ((0, "start"), (2, "end")))
    assert [(p.states, p.mass) for p in paths] == [
        (("start", "forest", "end"), F(1, 2)),
        (("start", "grass", "end"), F(1, 2)),
    ]
    distinguished = compatible_paths(
        *model(), 3, ((0, "start"), (1, "forest"), (2, "end"))
    )
    assert [p.states for p in distinguished] == [("start", "forest", "end")]
    assert compatible_paths(*model(), 3, ((0, "grass"),)) == ()


def test_alternative_observation_times_and_bad_inputs() -> None:
    assert compatible_paths(*model(), 3, ((1, "start"), (2, "end"))) == ()
    assert len(compatible_paths(*model(), 3, ((0, "start"), (2, "end")))) == 2
    with pytest.raises(ValueError):
        compatible_paths(*model(), 3, ((0, "start"), (0, "forest")))
    with pytest.raises(ValueError):
        compatible_paths(*model(), 3, ((3, "end"),))


def test_hidden_label_swap_preserves_endpoint_observation_probability() -> None:
    states, symbols, initial, transition, emission = model()
    renamed = (states[0], states[2], states[1], states[3])
    observed = ((0, "start"), (2, "end"))
    original = compatible_paths(
        states, symbols, initial, transition, emission, 3, observed
    )
    swapped = compatible_paths(
        renamed, symbols, initial, transition, emission, 3, observed
    )
    assert (
        sum(path.mass for path in original) == sum(path.mass for path in swapped) == 1
    )
    assert original[0].states != swapped[0].states


def test_identity_and_enumeration_limits_are_explicit() -> None:
    states, symbols, initial, transition, emission = model()
    with pytest.raises(ValueError, match="normalized"):
        compatible_paths(
            ("start", "forest", "grass", cast(str, 5)),
            symbols,
            initial,
            transition,
            emission,
            3,
            (),
        )
    with pytest.raises(ValueError, match="normalized"):
        compatible_paths(
            states,
            ("start", "forest", "grass", " "),
            initial,
            transition,
            emission,
            3,
            (),
        )
    with pytest.raises(ValueError, match="resource limit"):
        compatible_paths(states, symbols, initial, transition, emission, 10, ())
    with pytest.raises(ValueError, match="normalized"):
        compatible_paths(states, symbols, initial, transition, emission, 129, ())
