"""Paired observation and shared-date controls for synthetic histories."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.archaeology.shared_chronology import (
    JointHistory,
    common_forcing_history,
    sequence_witnesses,
)


def test_common_forcing_can_produce_a_compatible_noncausal_sequence() -> None:
    histories = (
        common_forcing_history(
            "common-forcing", "shared-calibration", F(9), F(1), F(2), F(1)
        ),
        JointHistory("reversed", "shared-calibration", F(9), F(11), F(10), F(1)),
        JointHistory("simultaneous", "shared-calibration", F(9), F(10), F(10), F(1)),
        JointHistory("outside-support", "other-calibration", F(9), F(10), F(11), F(4)),
    )
    retained, ordered = sequence_witnesses(histories, (F(11), F(12)), (F(11), F(12)))
    assert retained == ("common-forcing", "reversed", "simultaneous")
    assert ordered == ("common-forcing",)
    assert sequence_witnesses(histories, (F(15), F(15)), (F(15), F(15))) == ((), ())


def test_shared_shift_and_invalid_source_ownership() -> None:
    h = JointHistory("joint", "one-calibration", F(0), F(1), F(2), F(0))
    # Separate offsets could match both dates, but no supplied shared offset does.
    assert sequence_witnesses((h,), (F(1), F(1)), (F(3), F(3))) == ((), ())
    with pytest.raises(ValueError, match="unique"):
        sequence_witnesses((h, h), (F(0), F(1)), (F(0), F(2)))
    with pytest.raises(ValueError, match="date support"):
        sequence_witnesses((h,), (F(2), F(1)), (F(0), F(2)))
