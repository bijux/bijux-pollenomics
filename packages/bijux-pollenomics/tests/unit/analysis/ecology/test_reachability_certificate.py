"""Controls for exact interval coverage and concrete trajectories."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.ecology.reachability_certificate import enclose, witness


def test_exact_exclusion_touch_and_concrete_positive_control() -> None:
    initial, source, time = (F(0), F(1)), (F(1), F(2)), (F(1), F(2))
    parts = ((F(1), F(3, 2)), (F(3, 2), F(2)))
    result = enclose(initial, source, time, (F(6), F(7)), time_parts=parts)
    assert result.outer_parts == ((F(1), F(4)), (F(3, 2), F(5)))
    assert result.disposition == "excluded"
    assert (
        enclose(initial, source, time, (F(5), F(6)), time_parts=parts).disposition
        == "unresolved"
    )
    assert witness(
        initial,
        source,
        time,
        (F(1), F(1)),
        initial_value=F(0),
        source_value=F(1),
        sample_time=F(1),
    )
    assert not witness(
        initial,
        source,
        time,
        (F(1), F(1)),
        initial_value=F(0),
        source_value=F(2),
        sample_time=F(1),
    )


def test_padding_can_lose_an_exclusion_but_not_create_one() -> None:
    args = ((F(0), F(1)), (F(1), F(2)), (F(1), F(2)), (F(6), F(7)))
    parts = ((F(1), F(2)),)
    assert enclose(*args, time_parts=parts).disposition == "excluded"
    assert enclose(*args, time_parts=parts, padding=F(2)).disposition == "unresolved"


def test_refuses_invalid_or_incomplete_support() -> None:
    args = ((F(0), F(1)), (F(1), F(2)), (F(1), F(2)), (F(6), F(7)))
    for parts in ((), ((F(1), F(3, 2)),), ((F(1), F(5, 4)), (F(3, 2), F(2)))):
        with pytest.raises(ValueError):
            enclose(*args, time_parts=parts)
    with pytest.raises(ValueError):
        enclose(*args, time_parts=((F(1), F(2)),), padding=F(-1))
    with pytest.raises(ValueError):
        enclose((0.0, F(1)), *args[1:], time_parts=((F(1), F(2)),))  # type: ignore[arg-type]
