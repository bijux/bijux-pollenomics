"""Declared analytical profiles that require actual regional realizations."""

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.validation import (
    LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE,
)


def validate_analytical_regional_draw_requirement(
    fall_speed_profile: str, regional_draws_available: bool
) -> None:
    """Require supplied regional draws only for the declared LandClim profile."""
    if (
        fall_speed_profile == LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE
        and not regional_draws_available
    ):
        raise ValidationError(
            "The LandClim II analytical profile requires supplied regional_cover_draws"
        )
