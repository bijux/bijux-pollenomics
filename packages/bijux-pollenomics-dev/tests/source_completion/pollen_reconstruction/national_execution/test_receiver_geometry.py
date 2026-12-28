"""Exercise stated owner, units and full sample-support applicability."""

from dataclasses import replace
from decimal import Decimal
from hashlib import sha256

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.receiver_geometry import (
    CalendarBpSpan,
    GeometryEvidence,
    ReceiverOwner,
    assess_receiver_geometry,
)

OWNER = ReceiverOwner(1, 10, 100)
DIGEST = sha256(b"constructed geometry evidence").hexdigest()


def span(younger: str, older: str) -> CalendarBpSpan:
    """Form an exact signed BP1950 support span for the constructed controls."""
    return CalendarBpSpan(Decimal(younger), Decimal(older))


def evidence() -> GeometryEvidence:
    """A constructed same-owner, explicitly valid disk for gate controls only."""
    return GeometryEvidence(
        "declared-geometry",
        DIGEST,
        OWNER,
        False,
        Decimal("239"),
        "m",
        "disk",
        span("-40.5", "100.125"),
    )


@pytest.mark.parametrize(
    ("younger", "older", "status"),
    [
        ("-40.5", "-40.5", "receiver_geometry_qualified"),
        ("-40.5", "100.1249", "receiver_geometry_qualified"),
        ("0", "100.125", "sample_support_straddles_receiver_validity"),
        ("100.125", "100.125", "sample_support_outside_receiver_validity"),
        ("-50", "-40.5", "sample_support_straddles_receiver_validity"),
        ("-50", "-40.501", "sample_support_outside_receiver_validity"),
    ],
)
def test_closed_sample_support_obeys_half_open_geometry_validity(
    younger: str, older: str, status: str
) -> None:
    (result,) = assess_receiver_geometry(OWNER, span(younger, older), (evidence(),))
    assert result.status == status
    assert result.radius_m == (239 if status == "receiver_geometry_qualified" else None)


def test_cross_core_and_unknown_time_have_distinct_refusals() -> None:
    original = evidence()
    result = assess_receiver_geometry(
        OWNER,
        span("0", "40"),
        (
            replace(
                original,
                evidence_id="other-core",
                source_owner=ReceiverOwner(1, 20, 200),
            ),
            replace(original, evidence_id="same-core-undated", validity=None),
        ),
    )
    assert [row.status for row in result] == [
        "foreign_receiver_owner",
        "receiver_time_validity_unavailable",
    ]
    assert all(row.radius_m is None for row in result)
    assert all(row.evidence_ids for row in result)


def test_dated_request_with_no_receiver_receipt_has_no_fit_geometry() -> None:
    (result,) = assess_receiver_geometry(OWNER, span("0", "40"), ())
    assert result.status == "no_geometry_evidence"
    assert result.radius_m is None


def test_adjacent_validity_periods_do_not_split_or_double_count_a_thick_sample() -> (
    None
):
    left = evidence()
    right = replace(left, evidence_id="next-validity", validity=span("100.125", "200"))
    (thick,) = assess_receiver_geometry(OWNER, span("90", "110"), (left, right))
    assert thick.status == "conflicting_receiver_geometries"
    assert thick.evidence_ids == (left.evidence_id, right.evidence_id)
    assert thick.radius_m is None
    outcomes = assess_receiver_geometry(
        OWNER, span("100.125", "100.125"), (left, right)
    )
    assert [row.status for row in outcomes] == [
        "sample_support_outside_receiver_validity",
        "receiver_geometry_qualified",
    ]
    with pytest.raises(ValueError, match="identity is repeated"):
        assess_receiver_geometry(OWNER, span("90", "110"), (left, left))


def test_only_explicitly_qualified_area_converts_to_a_disk() -> None:
    shape = replace(
        evidence(), magnitude=Decimal("0.540"), units="km2", shape="unknown"
    )
    (refused,) = assess_receiver_geometry(OWNER, span("1", "30"), (shape,))
    assert refused.status == "receiver_shape_unqualified"
    assert refused.radius_m is None
    equivalent = replace(shape, shape="approved_area_equivalent_disk")
    (accepted,) = assess_receiver_geometry(OWNER, span("1", "30"), (equivalent,))
    assert accepted.radius_m == pytest.approx(414.5929793656)
    assert accepted.radius_m == pytest.approx(
        replace(equivalent, units="ha", magnitude=Decimal("54")).radius_m()
    )
    with pytest.raises(ValueError, match="malformed"):
        replace(equivalent, units="m")
    (absent,) = assess_receiver_geometry(OWNER, None, (equivalent,))
    assert absent.status == "sample_age_support_unavailable"
