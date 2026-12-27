"""Validate and seal the documented forward preparation profile."""

from __future__ import annotations

from numbers import Real
from typing import TYPE_CHECKING

import numpy as np

from bijux_pollenomics_lra.models.configuration import ForwardConfig
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.forward_buffers import capture_forward_array
from bijux_pollenomics_lra.models.validation import (
    _validate_draw_taxa,
    finite_number,
)

if TYPE_CHECKING:
    from bijux_pollenomics_lra.models.results import PreparedForwardInputs


def seal_prepared_forward_inputs(self: PreparedForwardInputs) -> None:
    """Bind consistent profile inputs without authenticating their sources."""
    if (
        not isinstance(self.taxa, tuple)
        or not self.taxa
        or any(not isinstance(name, str) or not name.strip() for name in self.taxa)
        or len(set(self.taxa)) != len(self.taxa)
    ):
        raise ValidationError("Prepared forward taxa must be unique nonempty strings")
    taxa_count = len(self.taxa)
    for name in (
        "local_k",
        "full_k",
        "ppe",
        "regional_deposition",
        "regional_cover",
    ):
        _validate_draw_taxa(getattr(self, name), list(self.taxa), name)
    names = (
        "local_k",
        "terrestrial_fraction",
        "ppe",
        "regional_deposition",
        "regional_cover",
        "full_k",
        "full_terrestrial_fraction",
        "ring_bounds_m",
    )
    captures = [
        capture_forward_array(
            getattr(self, name),
            name,
            dimensions=2 if name in {"local_k", "full_k", "ring_bounds_m"} else 1,
            positive=name == "ppe",
            allow_top_level_labels=name
            in {"local_k", "full_k", "ppe", "regional_deposition", "regional_cover"},
        )
        for name in names
    ]
    local_k, local_fraction, ppe, regional, cover, full_k, full_fraction, bounds = (
        item[0] for item in captures
    )
    local_count = local_k.shape[0]
    ring_count = full_k.shape[0]
    if (
        full_k.shape[1] != taxa_count
        or local_k.shape[1] != taxa_count
        or not 0 < local_count < ring_count
        or local_fraction.shape != (local_count,)
        or full_fraction.shape != (ring_count,)
        or bounds.shape != (ring_count, 2)
        or any(item.shape != (taxa_count,) for item in (ppe, regional, cover))
    ):
        raise ValidationError("Prepared forward input axes do not agree")
    config = ForwardConfig(
        local_count,
        self.local_basin_diameter_m,
        self.distance_weighting,
        self.regional_cover_profile,
        self.preparation_profile,
    )
    wind: object = self.wind_speed_m_s
    if (
        self.method_profile != "disqover-0.9.14-homogeneous-local-forward"
        or self.geometry_profile != "circular-shore-contiguous-v1"
        or self.kernel_basin_type != "peatland"
        or self.deposition_units != "relative-kernel-mass"
        or isinstance(wind, (bool, np.bool_))
        or not isinstance(wind, Real)
        or wind != 3.0
    ):
        raise ValidationError("Unsupported prepared forward source profile")
    cutoff_input: object = self.regional_cutoff_m
    if isinstance(cutoff_input, (bool, np.bool_)) or not isinstance(cutoff_input, Real):
        raise ValidationError("regional_cutoff_m must be numeric metres")
    cutoff = finite_number(
        cutoff_input, "regional_cutoff_m", minimum=0, strict_minimum=True
    )
    if cutoff_input != cutoff:
        raise ValidationError("regional_cutoff_m must be exactly representable")
    if (
        bounds[0, 0] != config.local_basin_diameter_m / 2
        or np.any(bounds[:, 1] <= bounds[:, 0])
        or np.any(bounds[1:, 0] != bounds[:-1, 1])
        or bounds[-1, 1] != cutoff
        or cutoff > 100_000
    ):
        raise ValidationError("Prepared forward ring geometry is inconsistent")
    if (
        not np.array_equal(local_k, full_k[:local_count])
        or not np.array_equal(local_fraction, full_fraction[:local_count])
        or np.any(full_fraction > 1)
        or not np.any(local_fraction > 0)
        or np.any((full_k == 0) & (full_fraction[:, None] > 0))
    ):
        raise ValidationError("Prepared forward kernel support is inconsistent")
    tolerance = (
        taxa_count * 0.000005 + 1e-12
        if config.regional_cover_profile == "disqover-rounded-fractions"
        else 1e-12
    )
    if np.any(cover > 1) or not np.isclose(cover.sum(), 1.0, rtol=0, atol=tolerance):
        raise ValidationError("Prepared forward cover does not match its profile")
    from bijux_pollenomics_lra.reconstruction.forward import _deposition_components

    expected, _ = _deposition_components(
        cover,
        np.zeros(taxa_count),
        full_k[local_count:],
        full_fraction[local_count:],
        ppe,
    )
    if not np.isfinite(expected).all() or not np.array_equal(regional, expected):
        raise ValidationError("Prepared regional deposition does not match its inputs")
    storage = {name: capture[1] for name, capture in zip(names, captures, strict=True)}
    # Local support is a verified prefix of the full ring buffers.
    storage["local_k"] = (storage["full_k"][0], local_k.shape)
    storage["terrestrial_fraction"] = (
        storage["full_terrestrial_fraction"][0],
        local_fraction.shape,
    )
    for name in names:
        object.__setattr__(self, name, storage[name])
    object.__setattr__(self, "distance_weighting", str(config.distance_weighting))
    object.__setattr__(self, "local_basin_diameter_m", config.local_basin_diameter_m)
    object.__setattr__(self, "regional_cutoff_m", cutoff)
    object.__setattr__(self, "_buffers_sealed", True)
