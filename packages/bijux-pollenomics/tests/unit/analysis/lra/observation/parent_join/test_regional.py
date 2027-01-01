from dataclasses import replace

import pytest

from bijux_pollenomics.analysis.lra.observation.parent_join.regional import (
    Parent,
    ParentKey,
    join_parents,
)


def key() -> ParentKey:
    return ParentKey(
        "lake",
        "bp",
        "w",
        "edition",
        ("grass", "cereal"),
        "ppe",
        "basin",
        "leave-out",
        "draw",
        "fraction",
    )


def test_order_edition_and_window_swaps_refuse_and_preserve_requests() -> None:
    original = key()
    parents = (Parent("p", original),)
    requests = (
        original,
        replace(original, taxa=("cereal", "grass")),
        replace(original, edition="other"),
        replace(original, window="other"),
    )
    results = join_parents(requests, parents)
    assert [result.status for result in results] == [
        "matched",
        "no_parent",
        "no_parent",
        "no_parent",
    ]
    assert results[0].parent == "p"
    assert all(result.parent is None for result in results[1:])


def test_duplicate_parents_and_unknown_keys_are_refused() -> None:
    original = key()
    result = join_parents((original,), (Parent("a", original), Parent("b", original)))[
        0
    ]
    assert (result.status, result.parent, result.candidates) == (
        "ambiguous",
        None,
        ("a", "b"),
    )
    with pytest.raises(ValueError):
        join_parents((original, original), ())
    with pytest.raises(ValueError):
        join_parents((replace(original, taxa=("grass", "grass")),), ())
    with pytest.raises(ValueError):
        join_parents((replace(original, units=""),), ())


def test_iterator_request_roster_is_refused() -> None:
    with pytest.raises(ValueError):
        join_parents(iter((key(),)), ())
