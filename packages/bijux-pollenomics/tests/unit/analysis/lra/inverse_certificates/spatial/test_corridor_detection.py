from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.spatial.corridor_detection import (
    minimum_max_run,
    separation,
)


def test_location_amplitude_noise_and_nuisance_controls() -> None:
    zero = (Q(0),) * 3
    k = ((Q(1, 2), Q(1, 2), Q(0)),)
    assert separation((zero,), ((Q(0), Q(0), Q(1)),), k) == 0
    assert separation((zero,), ((Q(1, 10), Q(0), Q(0)),), k) == Q(1, 20)
    assert separation((zero,), ((Q(1), Q(0), Q(0)),), k) == Q(1, 2)
    assert separation((zero,), (zero, (Q(1), Q(0), Q(0))), k) == 0
    assert separation((zero,), ((Q(0), Q(0), Q(1)),), k + ((Q(0), Q(0), Q(1)),)) == 1


def test_all_classifications_and_width_convention() -> None:
    assert minimum_max_run(((True, True, False), (False, True, True))) == 2
    assert minimum_max_run(((True, True, False), (True, False, True))) == 1
    assert minimum_max_run(((False, False, False),)) == 0
    with pytest.raises(ValueError):
        minimum_max_run(())
    with pytest.raises(ValueError):
        separation(((Q(0),),), (), ((Q(1),),))
