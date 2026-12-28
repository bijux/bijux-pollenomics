"""Keep the reviewed policy distinct from earlier source editions."""

import pytest

from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership.policy_time import (
    require_reviewed_policy_time,
)


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        "not-a-time",
        "2026-01-01T00:00:00",
        "2025-03-27T23:59:59Z",
        "2025-03-28T00:01:00+02:00",
    ],
)
def test_earlier_or_unscoped_capture_refuses(value: object) -> None:
    with pytest.raises(ValueError):
        require_reviewed_policy_time(value)


def test_later_utc_capture_is_eligible_for_policy_assessment() -> None:
    assert require_reviewed_policy_time("2025-03-28T00:00:00Z").utcoffset() is not None
