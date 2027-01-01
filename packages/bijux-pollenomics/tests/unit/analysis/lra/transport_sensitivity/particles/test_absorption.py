from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.transport_sensitivity.particles.absorption import (
    boundary_probability,
    particle_bounds,
)


def test_discrete_harmonic_solution_equals_continuum_at_all_grid_nodes():
    for intervals in range(2, 12):
        u = (
            [F(1)]
            + [boundary_probability(i, intervals, F(1)) for i in range(1, intervals)]
            + [F(0)]
        )
        for i in range(1, intervals):
            assert 2 * u[i] == u[i - 1] + u[i + 1]
            assert u[i] == 1 - F(i, intervals)
    with pytest.raises(ValueError):
        boundary_probability(1, 4, F(0))


def test_censored_and_rare_paths_never_become_negative_evidence():
    paths = ((-1,), (1, -1, -1), (1, 1, 1), (1,))
    assert particle_bounds(1, 4, paths, F(1, 4)) == (F(1, 4), F(1), F(1))
    assert particle_bounds(99, 100, ((1,),) * 10, F(1, 2))[1] > 0
    with pytest.raises(ValueError):
        particle_bounds(1, 4, ((-1, 1),), F(1, 2))


def test_figure_endpoints_match_exact_absorption_probability():
    from pathlib import Path
    from xml.etree import ElementTree

    from bijux_pollenomics.analysis.lra.transport_sensitivity.particles import (
        absorption,
    )

    root = ElementTree.parse(Path(absorption.__file__).with_suffix(".svg")).getroot()
    paths = root.findall("{http://www.w3.org/2000/svg}path")
    assert paths[1].attrib["d"] == "M55 35 L385 145"
    assert boundary_probability(1, 4, F(1)) == F(3, 4)
    # x=1/4 maps to (137.5,62.5) on the line in plot coordinates.
    assert F(35) + (F(145) - 35) / 4 == F(125, 2)


def test_one_shot_paths_are_refused_before_frequency_calculation():
    with pytest.raises(ValueError):
        particle_bounds(1, 4, iter(((-1,),)), F(1, 4))
