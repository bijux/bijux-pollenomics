import pytest


def test_missing_detections_retain_all_persistent_first_observations() -> None:
    from itertools import product

    from bijux_pollenomics.analysis.propagation.persistence.completions import (
        possible_persistent_starts,
    )

    ids = ("s1", "s2", "s3", "s4")
    for values in product((False, True, None), repeat=4):
        completions = product(
            *((False, True) if value is None else (value,) for value in values)
        )
        first = {
            next(
                (ids[index] for index in range(3) if row[index] and row[index + 1]),
                None,
            )
            for row in completions
        }
        observed, absent = possible_persistent_starts(ids, values)
        assert set(observed) == first - {None}
        assert absent == (None in first)
    assert possible_persistent_starts(ids, (True, None, False, True)) == (("s1",), True)
    with pytest.raises(ValueError):
        possible_persistent_starts(("s1", "s1"), (True, None))
    with pytest.raises(ValueError):
        possible_persistent_starts(("s1",), (1,))  # type: ignore[arg-type]
