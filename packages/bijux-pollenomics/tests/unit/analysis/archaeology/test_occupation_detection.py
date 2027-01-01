"""Exact synthetic seasonal/permanent occupation controls."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.archaeology.occupation_detection import (
    OccupationModel,
    PhaseObservation,
    permanent_bounds,
)


def model(p: F, short: F, long: F) -> OccupationModel:
    return OccupationModel(3, 12, 12, p, short, long)


def test_equal_detection_laws_cannot_identify_permanent_fraction() -> None:
    seasonal = model(F(0), F(1, 2), F(1, 2))
    permanent = model(F(1), F(1, 2), F(1, 2))
    bounds = permanent_bounds((seasonal, permanent), observed_probability=F(1, 2))
    assert (bounds.minimum, bounds.maximum) == (F(0), F(1))
    assert bounds.minimum_witness == seasonal
    assert bounds.maximum_witness == permanent
    assert seasonal.observation_probability == permanent.observation_probability


def test_calibrated_detection_and_zero_detection_are_separate() -> None:
    family = tuple(model(F(p, 2), F(1, 4), F(3, 4)) for p in range(3))
    identified = permanent_bounds(family, observed_probability=F(1, 2))
    assert identified.minimum == identified.maximum == F(1, 2)
    invisible = tuple(model(F(p), F(0), F(0)) for p in range(2))
    unresolved = permanent_bounds(invisible, observed_probability=F(0))
    assert (unresolved.minimum, unresolved.maximum) == (F(0), F(1))
    with pytest.raises(ValueError, match="incompatible"):
        permanent_bounds(invisible, observed_probability=F(1, 2))


def test_identity_and_model_refusals_do_not_infer_occupation() -> None:
    assert not PhaseObservation("synthetic-site", None, True).phase_qualified
    assert PhaseObservation("synthetic-site", "phase-a", True).phase_qualified
    with pytest.raises(ValueError, match="site"):
        PhaseObservation("", "phase-a", True)
    with pytest.raises(ValueError, match="duration"):
        OccupationModel(12, 3, 12, F(1), F(0), F(1))
    with pytest.raises(ValueError, match="detection"):
        model(F(1, 2), F(3, 4), F(1, 4))


def test_invalid_site_and_phase_identities_are_refused() -> None:
    for site, phase in (("  ", "phase"), (123, "phase"), ("site", "  "), ("site", 123)):
        with pytest.raises(ValueError, match="site"):
            PhaseObservation(site, phase, True)  # type: ignore[arg-type]


def test_bound_model_to_exact_site_and_phase_roster() -> None:
    from bijux_pollenomics.analysis.archaeology.occupation_detection import (
        PhaseDuration,
        RosterCandidate,
        roster_permanent_bounds,
    )

    roster = (
        PhaseObservation("site-a", "early", True),
        PhaseObservation("site-b", "early", False),
    )
    calibrated = model(F(1, 2), F(1, 4), F(3, 4))
    assignments = (
        PhaseDuration("site-a", "early", 3),
        PhaseDuration("site-b", "early", 12),
    )
    candidate = RosterCandidate(calibrated, assignments)
    bounds = roster_permanent_bounds(roster, (candidate,), observed_probability=F(1, 2))
    assert bounds.minimum == bounds.maximum == F(1, 2)
    assert bounds.minimum_witness is candidate
    assert bounds.maximum_witness is candidate
    alternate = RosterCandidate(
        calibrated,
        (PhaseDuration("site-a", "early", 12), PhaseDuration("site-b", "early", 3)),
    )
    reversed_bounds = roster_permanent_bounds(
        roster, (alternate, candidate), observed_probability=F(1, 2)
    )
    assert reversed_bounds.minimum_witness is alternate
    assert reversed_bounds.maximum_witness is alternate
    assert reversed_bounds.minimum_witness.assignments != candidate.assignments
    with pytest.raises(ValueError, match="duplicate"):
        roster_permanent_bounds(
            (roster[0], roster[0]), (candidate,), observed_probability=F(1, 2)
        )
    with pytest.raises(ValueError, match="unqualified"):
        roster_permanent_bounds(
            (PhaseObservation("site-a", None, True),),
            (candidate,),
            observed_probability=F(1, 2),
        )
    with pytest.raises(ValueError, match="exactly once"):
        roster_permanent_bounds(
            roster,
            (RosterCandidate(calibrated, (assignments[0], assignments[0])),),
            observed_probability=F(1, 2),
        )
    wrong_fraction = RosterCandidate(model(F(0), F(1, 4), F(3, 4)), assignments)
    with pytest.raises(ValueError, match="differs"):
        roster_permanent_bounds(roster, (wrong_fraction,), observed_probability=F(1, 4))


def test_roster_flags_exclude_zero_probability_assignments() -> None:
    from bijux_pollenomics.analysis.archaeology.occupation_detection import (
        PhaseDuration,
        RosterCandidate,
        roster_permanent_bounds,
    )

    roster = (
        PhaseObservation("a", "phase", True),
        PhaseObservation("b", "phase", False),
    )
    deterministic = model(F(1, 2), F(0), F(1))
    impossible = RosterCandidate(
        deterministic, (PhaseDuration("a", "phase", 3), PhaseDuration("b", "phase", 12))
    )
    supported = RosterCandidate(
        deterministic, (PhaseDuration("a", "phase", 12), PhaseDuration("b", "phase", 3))
    )
    result = roster_permanent_bounds(
        roster, (impossible, supported), observed_probability=F(1, 2)
    )
    assert result.minimum_witness is supported
    assert result.maximum_witness is supported
    with pytest.raises(ValueError, match="detection flags"):
        roster_permanent_bounds(roster, (impossible,), observed_probability=F(1, 2))
    # Both outcomes have positive probability under nondeterministic detection.
    nondeterministic = model(F(1, 2), F(1, 4), F(3, 4))
    uncertain = RosterCandidate(nondeterministic, impossible.assignments)
    result = roster_permanent_bounds(roster, (uncertain,), observed_probability=F(1, 2))
    assert result.minimum_witness is uncertain
