"""Caller-declared scalar radial comparisons for paired LRA."""

from __future__ import annotations

from dataclasses import dataclass

from bijux_pollenomics_lra.models.errors import ValidationError


@dataclass(frozen=True, slots=True)
class RadialSupportContract:
    """Record the decision and origin identities of a scalar-radius comparison.

    These declarations do not establish that differently centered footprints
    overlap, that a radial kernel has complete physical support, or that the
    input geometry is scientifically valid.
    """

    mode: str
    local_origin_id: str
    regional_origin_id: str
    decision_id: str
    comparison_id: str = ""
    interpretation: str = ""

    def __post_init__(self) -> None:
        """Refuse unnamed or ambiguous decisions without interpreting them."""
        for value in (
            self.mode,
            self.local_origin_id,
            self.regional_origin_id,
            self.decision_id,
        ):
            if type(value) is not str or not value or value != value.strip():
                raise ValidationError(
                    "Radial support requires exact nonempty decision and origin identifiers"
                )
        if self.mode not in {"matched-radii-v1", "named-radii-comparison-v1"}:
            raise ValidationError("Unknown radial support comparison")
        for value in (self.comparison_id, self.interpretation):
            if type(value) is not str or value != value.strip():
                raise ValidationError(
                    "Radial comparison description must be an exact string"
                )
        if self.mode == "named-radii-comparison-v1":
            if not self.comparison_id or not self.interpretation:
                raise ValidationError(
                    "Different radial support requires a named and interpreted comparison"
                )
        elif self.comparison_id or self.interpretation:
            raise ValidationError(
                "Matched radial support does not take a contrast declaration"
            )
