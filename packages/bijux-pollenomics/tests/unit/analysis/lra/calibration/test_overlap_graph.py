from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.calibration.overlap_graph import identify


def test_connected_and_disconnected_taxon_components():
    taxa = ("a", "b", "c", "unsupported")
    coefficients = ((Q(1), Q(1), Q(0), Q(0)), (Q(0), Q(1), Q(1), Q(0)))
    probabilities = ((Q(1, 3), Q(2, 3), Q(0), Q(0)), (Q(0), Q(2, 5), Q(3, 5), Q(0)))
    assert identify(taxa, coefficients, probabilities) == (
        (("a", Q(1)), ("b", Q(2)), ("c", Q(3))),
        (("unsupported", Q(1)),),
    )
    assert identify(taxa, coefficients[:1], probabilities[:1]) == (
        (("a", Q(1)), ("b", Q(2))),
        (("c", Q(1)),),
        (("unsupported", Q(1)),),
    )


def test_inconsistent_cycles_and_unsupported_observations_are_refused():
    taxa = ("a", "b")
    coefficients = ((Q(1), Q(1)), (Q(1), Q(1)))
    with pytest.raises(ValueError, match="inconsistent"):
        identify(taxa, coefficients, ((Q(1, 2), Q(1, 2)), (Q(1, 3), Q(2, 3))))
    with pytest.raises(ValueError, match="support"):
        identify(taxa, ((Q(1), Q(0)),), ((Q(1, 2), Q(1, 2)),))


def test_disconnected_overlapping_pairs_have_independent_scales():
    taxa = ("a", "b", "c", "d", "absent")
    coeff = ((Q(1), Q(1), Q(0), Q(0), Q(0)), (Q(0), Q(0), Q(1), Q(1), Q(0)))
    laws = ((Q(1, 3), Q(2, 3), Q(0), Q(0), Q(0)), (Q(0), Q(0), Q(1, 4), Q(3, 4), Q(0)))
    assert identify(taxa, coeff, laws) == (
        (("a", Q(1)), ("b", Q(2))),
        (("c", Q(1)), ("d", Q(3))),
        (("absent", Q(1)),),
    )
    # Both productivity vectors produce the same complete plot laws.
    for rho in ((Q(1), Q(2), Q(1), Q(3), Q(1)), (Q(1), Q(2), Q(7), Q(21), Q(9))):
        for row, law in zip(coeff, laws, strict=True):
            weighted = tuple(a * b for a, b in zip(row, rho, strict=True))
            assert tuple(x / sum(weighted) for x in weighted) == law


def test_unhashable_taxon_identity_is_refused():
    with pytest.raises(ValueError, match="identities"):
        identify((["a"],), ((Q(1),),), ((Q(1),),))  # type: ignore[arg-type]
