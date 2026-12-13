"""Equal input records retain a deterministic manifest identity."""

from dataclasses import replace
import json

import pytest

from bijux_pollenomics.analysis.propagation.candidates import (
    DEFAULT_PROPAGATION_SCENARIO,
)
from bijux_pollenomics.analysis.propagation.network import generate_propagation_network

from .support import event, scenario


def test_equal_numeric_duplicate_representative_is_order_independent() -> None:
    older = event("older", younger_bp=5600, older_bp=5600)
    duplicate = replace(older, younger_bp=5600.0, older_bp=5600.0)
    younger = event(
        "younger", latitude=55.7, longitude=13.19, younger_bp=5500, older_bp=5500
    )
    first = generate_propagation_network((older, duplicate, younger))
    second = generate_propagation_network((duplicate, older, younger))
    assert first.duplicate_input_event_count == second.duplicate_input_event_count == 1
    assert first.event_manifest_digest == second.event_manifest_digest
    assert json.dumps(first.as_dict(), sort_keys=True) == json.dumps(
        second.as_dict(), sort_keys=True
    )
    assert scenario(first, DEFAULT_PROPAGATION_SCENARIO.scenario_id).directed_candidates
    conflict = replace(older, younger_bp=5599, older_bp=5599)
    with pytest.raises(ValueError, match="conflicting records"):
        generate_propagation_network((older, conflict, younger))
