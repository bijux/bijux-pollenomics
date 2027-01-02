from fractions import Fraction as F

import pytest

from bijux_pollenomics_dev.source_completion.love.tv_uniqueness import (
    anchored_optimum,
    objective,
)


def test_connected_penalty_distinguishes_observationally_equivalent_states() -> None:
    for penalty in (F(1, 10), F(1), F(8)):
        assert objective((F(1, 2), F(1, 2)), F(1), penalty, connected=True) == 0
        assert objective((F(0), F(1)), F(1), penalty, connected=True) == penalty
        assert objective((F(1), F(0)), F(1), penalty, connected=True) == penalty
        assert objective((F(0), F(1)), F(1), penalty, connected=False) == 0
        assert objective((F(1), F(0)), F(1), penalty, connected=False) == 0


def test_anchored_solution_satisfies_global_exact_square_certificate() -> None:
    for observation in (F(-1), F(0), F(1, 2), F(1), F(2)):
        for penalty in (F(1, 2), F(2)):
            optimum = anchored_optimum(observation, penalty)
            for x in (F(0), F(1, 4), F(1, 2), F(3, 4), F(1)):
                difference = (
                    (x - observation) ** 2
                    + penalty * x
                    - ((optimum - observation) ** 2 + penalty * optimum)
                )
                assert difference >= (x - optimum) ** 2
    assert anchored_optimum(F(1, 2), F(1, 2)) == F(1, 4)
    assert anchored_optimum(F(1, 2), F(2)) == 0


def test_invalid_parameters_are_refused() -> None:
    with pytest.raises(ValueError):
        objective((F(-1), F(1)), F(1), F(1), connected=True)
    with pytest.raises(ValueError):
        objective((F(0), F(1)), F(1), F(0), connected=True)
    with pytest.raises(ValueError):
        anchored_optimum(F(1), F(-1))
    with pytest.raises(ValueError):
        anchored_optimum(0.5, F(1))  # type: ignore[arg-type]
