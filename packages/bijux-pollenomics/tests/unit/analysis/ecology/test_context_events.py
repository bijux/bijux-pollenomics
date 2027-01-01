"""Finite joint archaeological context-to-event ambiguity controls."""

import pytest

from bijux_pollenomics.analysis.ecology.context_events import Context, event_bounds


def test_shared_event_and_distinct_event_witnesses() -> None:
    contexts = (
        Context("sample a", ("event 1", "event 2")),
        Context("sample b", ("event 1", "event 2")),
    )
    result = event_bounds(contexts, (("event 1", "event 1"), ("event 1", "event 2")))
    assert (result.minimum, result.maximum) == (1, 2)
    assert result.minimum_witness == ("event 1", "event 1")
    assert result.maximum_witness == ("event 1", "event 2")
    # The omitted assignments are not silently introduced from marginal options.
    restricted = event_bounds(contexts, (("event 1", "event 1"),))
    assert (restricted.minimum, restricted.maximum) == (1, 1)


def test_invalid_assignment_and_missing_observations_refused() -> None:
    context = Context("sample", ("event 1",))
    with pytest.raises(ValueError, match="compatible"):
        event_bounds((context,), (("event 2",),))
    with pytest.raises(ValueError, match="nonempty"):
        event_bounds((), ())
    with pytest.raises(ValueError):
        Context("sample", ())
