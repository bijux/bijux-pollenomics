"""Qualify receiver dimensions against a native owner and explicit calendar-BP support."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from math import isfinite, pi, sqrt
import re
from typing import Literal

GeometryStatus = Literal[
    "no_geometry_evidence",
    "foreign_receiver_owner",
    "physical_receiver_identity_unverified",
    "receiver_time_validity_unavailable",
    "receiver_shape_unqualified",
    "sample_age_support_unavailable",
    "sample_support_outside_receiver_validity",
    "sample_support_straddles_receiver_validity",
    "conflicting_receiver_geometries",
    "receiver_geometry_qualified",
]


@dataclass(frozen=True, order=True, slots=True)
class ReceiverOwner:
    """The registered native site, collection unit and dataset jointly identify a target."""

    site_id: int
    collection_unit_id: int
    dataset_id: int

    def __post_init__(self) -> None:
        """Require exact native identifiers on all three owner axes."""
        if any(
            type(value) is not int or value < 1
            for value in (self.site_id, self.collection_unit_id, self.dataset_id)
        ):
            raise ValueError("Receiver needs positive native owner IDs")


@dataclass(frozen=True, slots=True)
class CalendarBpSpan:
    """Signed calendar years before 1950 in younger-to-older order.

    Sample uncertainty is closed. Receiver validity uses the same endpoints
    with an excluded older edge, so adjacent validity periods cannot both own
    a point on their boundary.
    """

    younger_bp: Decimal
    older_bp: Decimal

    def __post_init__(self) -> None:
        """Require finite, ordered endpoints without rounding or clipping."""
        if (
            not isinstance(self.younger_bp, Decimal)
            or not isinstance(self.older_bp, Decimal)
            or not self.younger_bp.is_finite()
            or not self.older_bp.is_finite()
            or self.younger_bp > self.older_bp
        ):
            raise ValueError("Receiver geometry needs ordered exact calendar-BP bounds")


@dataclass(frozen=True, slots=True)
class GeometryEvidence:
    """One receiver claim from an already qualified source producer.

    The producer establishes the meaning of the source and owner binding.
    A verified digest or geometry role alone cannot establish those facts.
    """

    evidence_id: str
    source_sha256: str
    source_owner: ReceiverOwner | None
    foreign_receiver: bool
    magnitude: Decimal
    units: Literal["m", "m2", "ha", "km2"]
    shape: Literal["unknown", "disk", "approved_area_equivalent_disk"]
    validity: CalendarBpSpan | None = None

    def __post_init__(self) -> None:
        """Reject incompatible source dimensions and invalid evidence fields."""
        if (
            not self.evidence_id
            or re.fullmatch(r"[a-f0-9]{64}", self.source_sha256) is None
            or type(self.foreign_receiver) is not bool
            or self.foreign_receiver
            and self.source_owner is not None
            or not isinstance(self.magnitude, Decimal)
            or not self.magnitude.is_finite()
            or self.magnitude <= 0
            or self.units not in {"m", "m2", "ha", "km2"}
            or self.shape not in {"unknown", "disk", "approved_area_equivalent_disk"}
            or self.validity is not None
            and self.validity.younger_bp == self.validity.older_bp
            or self.shape == "disk"
            and self.units != "m"
            or self.shape == "approved_area_equivalent_disk"
            and self.units == "m"
        ):
            raise ValueError("Receiver geometry evidence is malformed")

    def radius_m(self) -> float | None:
        """Convert only a declared disk or expressly qualified area approximation."""
        if self.shape == "unknown":
            return None
        value = float(self.magnitude)
        if self.shape == "approved_area_equivalent_disk":
            # Apply the scale after the square root to avoid intermediate area overflow.
            scale = {"m2": 1, "ha": 100, "km2": 1000}[self.units]
            value = sqrt(value / pi) * scale
        if not isfinite(value) or value <= 0 or not isfinite(2 * value):
            raise ValueError("Receiver geometry is outside the engine metre range")
        return value


@dataclass(frozen=True, slots=True)
class GeometryAssessment:
    """A pre-fit disposition, carrying a dimension only on qualified geometry."""

    status: GeometryStatus
    evidence_ids: tuple[str, ...]
    radius_m: float | None = None


def _status(
    owner: ReceiverOwner, sample: CalendarBpSpan | None, evidence: GeometryEvidence
) -> GeometryStatus:
    if evidence.foreign_receiver or (
        evidence.source_owner is not None and evidence.source_owner != owner
    ):
        return "foreign_receiver_owner"
    if evidence.source_owner is None:
        return "physical_receiver_identity_unverified"
    validity = evidence.validity
    if validity is None:
        return "receiver_time_validity_unavailable"
    if evidence.shape == "unknown":
        return "receiver_shape_unqualified"
    if sample is None:
        return "sample_age_support_unavailable"
    if sample.older_bp < validity.younger_bp or sample.younger_bp >= validity.older_bp:
        return "sample_support_outside_receiver_validity"
    if sample.younger_bp < validity.younger_bp or sample.older_bp >= validity.older_bp:
        return "sample_support_straddles_receiver_validity"
    return "receiver_geometry_qualified"


def assess_receiver_geometry(
    owner: ReceiverOwner,
    sample: CalendarBpSpan | None,
    candidates: Sequence[GeometryEvidence],
) -> tuple[GeometryAssessment, ...]:
    """Retain all reasons and qualify at most one dimension for a protected fit."""
    if not candidates:
        return (GeometryAssessment("no_geometry_evidence", ()),)
    if len({item.evidence_id for item in candidates}) != len(candidates):
        raise ValueError("Receiver geometry evidence identity is repeated")
    assessed = [(item, _status(owner, sample, item)) for item in candidates]
    compatible = tuple(
        item.evidence_id
        for item, status in assessed
        if status
        in {"receiver_geometry_qualified", "sample_support_straddles_receiver_validity"}
    )
    if len(compatible) > 1:
        return (GeometryAssessment("conflicting_receiver_geometries", compatible),)
    return tuple(
        GeometryAssessment(
            status,
            (item.evidence_id,),
            item.radius_m() if status == "receiver_geometry_qualified" else None,
        )
        for item, status in assessed
    )
