"""Caller-declared coordinate semantics for paired LRA series."""

from __future__ import annotations

from dataclasses import asdict, dataclass

from bijux_pollenomics_lra.models.errors import ValidationError


@dataclass(frozen=True, slots=True)
class SeriesCoordinateAxis:
    """A caller's axis kind, unit, common reference and support identity.

    The reference and support are caller-defined exact identifiers, not evidence
    that the associated chronology, datum, or samples have been qualified.
    """

    kind: str
    unit: str
    reference: str
    support: str


@dataclass(frozen=True, slots=True)
class SeriesCoordinateContract:
    """Declare the same coordinate semantics and a pairing decision on both axes."""

    local: SeriesCoordinateAxis
    regional: SeriesCoordinateAxis
    decision_id: str

    def admitted(self) -> dict[str, object]:
        """Validate and snapshot a narrow, explicitly declared compatibility claim."""
        if (
            type(self.local) is not SeriesCoordinateAxis
            or type(self.regional) is not SeriesCoordinateAxis
        ):
            raise ValidationError(
                "Series coordinate contract requires two declared axes"
            )
        units = {"age": {"year"}, "depth": {"m", "cm"}}
        for axis in (self.local, self.regional):
            for value in (axis.kind, axis.unit, axis.reference, axis.support):
                if type(value) is not str or not value or value != value.strip():
                    raise ValidationError(
                        "Series coordinate axis fields require nonempty exact identifiers"
                    )
            if axis.kind not in units or axis.unit not in units[axis.kind]:
                raise ValidationError("Unsupported series coordinate kind or unit")
        if (
            type(self.decision_id) is not str
            or not self.decision_id
            or self.decision_id != self.decision_id.strip()
        ):
            raise ValidationError(
                "Series coordinate contract requires an exact decision identity"
            )
        if self.local != self.regional:
            raise ValidationError(
                "Local and regional coordinate declarations are incompatible",
                reason_code="incompatible_coordinate_contract",
            )
        return {"profile": "declared-coordinate-compatibility-v1", **asdict(self)}
