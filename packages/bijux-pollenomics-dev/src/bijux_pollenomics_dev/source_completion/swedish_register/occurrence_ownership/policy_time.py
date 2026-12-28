"""Constrain the reviewed public policy to later captured source editions."""

from datetime import UTC, date, datetime

_REVIEWED_POLICY_APPROVAL = date(2025, 3, 27)


def require_reviewed_policy_time(value: object) -> datetime:
    """Require a timezone-aware capture strictly after policy approval day.

    The reviewed policy states an approval date, not a time of day. Same-day
    captures are therefore refused rather than assuming that policy was in force.
    A timestamp is an evidence claim, not authentication of the acquisition.
    """
    if not isinstance(value, str):
        raise ValueError("Source capture time is invalid")
    try:
        captured = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if captured.utcoffset() is None:
            raise ValueError("Source capture time lacks an offset")
        if captured.astimezone(UTC).date() <= _REVIEWED_POLICY_APPROVAL:
            raise ValueError("Source capture does not follow reviewed policy approval")
        return captured
    except (OverflowError, ValueError) as error:
        raise ValueError(
            "Source capture time is outside reviewed policy scope"
        ) from error
