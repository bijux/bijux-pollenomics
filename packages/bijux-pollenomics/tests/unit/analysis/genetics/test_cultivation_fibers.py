"""Exact conditional genetic-pollen fiber and dependence controls."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.genetics.cultivation_fibers import (
    Atom,
    conditionally_independent,
    observation_fiber,
)


def atom(
    history: str,
    cultivation: int,
    genetic: bool,
    pollen: bool,
    mass: F,
    change: int = 1,
    continuity: bool = True,
) -> Atom:
    return Atom(
        history,
        "shared clock",
        F(cultivation),
        F(change),
        continuity,
        genetic,
        pollen,
        mass,
    )


def test_joint_genetics_can_identify_a_contrast_in_one_declared_model() -> None:
    law = (
        atom("natural", 0, False, True, F(1, 2)),
        atom("coupled", 1, True, True, F(1, 2)),
    )
    assert observation_fiber(
        law, chronology="shared clock", pollen=True, genetic=None
    ).cultivation_values == (F(0), F(1))
    joint = observation_fiber(law, chronology="shared clock", pollen=True, genetic=True)
    assert joint.cultivation_values == (F(1),)
    assert joint.continuity_possible and joint.ecological_change_forced
    assert conditionally_independent(law)


def test_genetic_information_need_not_identify_cultivation() -> None:
    law = tuple(
        atom(f"group {int(g)}", c, g, True, F(1, 4), change=c)
        for g in (False, True)
        for c in (0, 1)
    )
    pollen = observation_fiber(
        law, chronology="shared clock", pollen=True, genetic=None
    )
    joint = observation_fiber(law, chronology="shared clock", pollen=True, genetic=True)
    assert len(pollen.histories) == 2 and len(joint.histories) == 1
    assert pollen.cultivation_values == joint.cultivation_values == (F(0), F(1))
    # The complete genetic law is identical under the two cultivation states.
    for cultivation in (F(0), F(1)):
        mass = sum((a.mass for a in law if a.cultivation == cultivation), F(0))
        genetic_positive = sum(
            (a.mass for a in law if a.cultivation == cultivation and a.genetic), F(0)
        )
        assert genetic_positive / mass == F(1, 2)
    assert joint.continuity_possible and not joint.ecological_change_forced


def test_shared_latent_noise_and_incompatible_observation() -> None:
    law = (
        atom("same history", 0, False, False, F(1, 2)),
        atom("same history", 0, True, True, F(1, 2)),
    )
    assert not conditionally_independent(law)
    with pytest.raises(ValueError, match="no support"):
        observation_fiber(law, chronology="shared clock", pollen=True, genetic=False)
    with pytest.raises(ValueError, match="no support"):
        observation_fiber(law, chronology="unmatched clock", pollen=True, genetic=True)
