"""Duplicated source observations cannot acquire order-dependent countries."""

from copy import deepcopy
from itertools import permutations

import pytest

from .support import derive, source_rows


def test_conflicting_country_owners_refuse_before_attribution_in_every_order() -> None:
    rows = source_rows()
    original = rows["observations"][0]
    conflicting = {**original, "country_code": "DK"}
    messages = []
    for order in permutations((original, conflicting)):
        candidate = {**rows, "observations": list(order)}
        with pytest.raises(
            ValueError, match="conflicting source observation country"
        ) as error:
            derive(candidate)
        messages.append(str(error.value))
    assert messages[0] == messages[1]
    assert "DK" in messages[0] and "SE" in messages[0]


def test_same_country_duplicate_remains_a_deterministic_refusal() -> None:
    rows = source_rows()
    original = rows["observations"][0]
    duplicate = deepcopy(original)
    rows["observations"] = [original, duplicate]
    result = derive(rows)
    assert not result.nodes
    assert result.admission_refusals[0].reason_code == "duplicate_source_observation"
    assert result.admission_refusals[0].country_code == "SE"
    assert result.reconciliation.duplicate_observation_row_count == 1
    assert result == derive({**rows, "observations": [duplicate, original]})


def test_missing_country_is_distinct_from_literal_missing_marker() -> None:
    rows = source_rows()
    original = {**rows["observations"][0], "country_code": None}
    literal = {**original, "country_code": "<missing>"}
    messages = []
    for order in permutations((original, literal)):
        with pytest.raises(
            ValueError, match="conflicting source observation country"
        ) as error:
            derive({**rows, "observations": list(order)})
        messages.append(str(error.value))
    assert messages[0] == messages[1]


def test_conflicting_values_in_same_country_keep_reconciliation_order_independent() -> (
    None
):
    rows = source_rows()
    original = rows["observations"][0]
    other = {**original, "source_element_type": "stomata"}
    forward = derive({**rows, "observations": [original, other, original]})
    reverse = derive({**rows, "observations": [other, original, original]})
    assert forward == reverse
    assert forward.admission_refusals[0].reason_code == "duplicate_source_observation"
