"""Source probabilities cannot disappear or cross a domain boundary in coercion."""

from fractions import Fraction
from typing import Any

import numpy as np
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.workflows.observation import sample_pollen_observations


def draw(values: Any) -> dict[str, Any]:
    return sample_pollen_observations(
        values,
        effort=10,
        repeats=2,
        seed=1,
        coverage=0.9,
        prediction_sha256="a" * 64,
        effort_evidence_sha256="b" * 64,
    ).as_dict()


@pytest.mark.parametrize(
    "value",
    [
        Fraction(-1, 10**400),
        Fraction(1, 10**400),
        Fraction(10**400 + 1, 10**400),
        Fraction(10**400 - 1, 10**400),
    ],
)
def test_fraction_lost_at_binary64_boundary_refuses_before_rng(
    value: Fraction, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unexpected_rng(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("RNG used before input validation")

    monkeypatch.setattr(np.random, "PCG64", unexpected_rng)
    with pytest.raises(ValidationError):
        draw({"a": value, "b": 0 if value > Fraction(1, 2) else 1})


def test_zero_one_representable_subnormal_and_fraction_keep_support() -> None:
    assert draw({"a": Fraction(0), "b": Fraction(1)})["declaration"][
        "input_pollen_fraction"
    ] == {"a": 0, "b": 1}
    assert (
        draw({"a": Fraction(1, 2**1074), "b": 1})["declaration"][
            "input_pollen_fraction"
        ]["a"]
        == 5e-324
    )
    assert draw({"a": Fraction(1, 4), "b": Fraction(3, 4)})["declaration"][
        "input_pollen_fraction"
    ] == {"a": 0.25, "b": 0.75}


class StatefulFloat(float):
    calls = 0

    def __float__(self) -> float:
        self.calls += 1
        return super().__float__()


def test_opaque_real_is_converted_only_once() -> None:
    value = StatefulFloat(0.5)
    result = draw({"a": value, "b": 0.5})
    assert value.calls == 1
    assert result["declaration"]["input_pollen_fraction"]["a"] == 0.5


def test_longdouble_support_loss_refuses_when_platform_can_represent_it() -> None:
    if np.finfo(np.longdouble).minexp >= -1074:
        pytest.skip("platform longdouble cannot represent this value")
    value = np.longdouble("1e-400")
    with pytest.raises(ValidationError):
        draw({"a": value, "b": 1})
