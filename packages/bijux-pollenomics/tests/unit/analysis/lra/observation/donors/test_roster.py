from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.observation.donors.roster import Donor, dispositions


def test_alias_ties_cap_and_unknown_are_accounted_once():
    rows = (
        Donor("alias", "target", Q(0), True),
        Donor("z", "z-basin", Q(2), True),
        Donor("a", "a-basin", Q(2), True),
        Donor("unknown", None, Q(1), True),
        Donor("distant", "far", Q(5), True),
        Donor("excluded", "e", Q(1), False),
    )
    assert dict(dispositions(rows, "target", Q(3), 1)) == {
        "a": "selected",
        "alias": "target-alias",
        "distant": "outside-extent",
        "excluded": "ineligible",
        "unknown": "unresolved",
        "z": "cap-excluded",
    }
    assert dispositions((), "target", Q(3), 1) == ()
    assert dict(dispositions((rows[1],), "target", Q(3), 0)) == {"z": "cap-excluded"}


def test_duplicate_source_and_invalid_distance_refused():
    d = Donor("s", "basin", Q(1), True)
    with pytest.raises(ValueError):
        dispositions((d, d), "target", Q(3), 1)
    with pytest.raises(ValueError):
        dispositions((Donor("s", "basin", Q(-1), True),), "target", Q(3), 1)


def test_physical_aliases_do_not_inflate_the_selected_pool():
    rows = (
        Donor("a", "lake", Q(1), True),
        Donor("b", "lake", Q(2), True),
        Donor("c", "other", Q(3), True),
    )
    assert dict(dispositions(rows, "target", Q(5), 2)) == {
        "a": "selected",
        "b": "duplicate-physical",
        "c": "selected",
    }


def test_single_pass_roster_retains_alias_and_last_independent_donor():
    rows = (
        Donor("alias", "target", Q(0), True),
        Donor("other", "independent-basin", Q(1), True),
    )
    assert dict(dispositions(iter(rows), "target", Q(3), 2)) == {
        "alias": "target-alias",
        "other": "selected",
    }
    assert dict(dispositions(iter(rows[:1]), "target", Q(3), 2)) == {
        "alias": "target-alias"
    }
    with pytest.raises(ValueError):
        dispositions(iter((rows[0], rows[0])), "target", Q(3), 2)
