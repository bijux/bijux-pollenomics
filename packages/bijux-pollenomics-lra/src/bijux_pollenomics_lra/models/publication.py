"""Explicit input and method contracts for historical multi-site REVEALS."""

from __future__ import annotations

from dataclasses import dataclass
from numbers import Real
from typing import Any, cast

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.models.covariance import covariance_validation_error
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.labeled_axes import (
    align_site_bin_matrix,
    align_taxon_parameter,
    reject_embedded_labels,
)
from bijux_pollenomics_lra.models.uncertainty_source import _snapshot_uncertainty
from bijux_pollenomics_lra.models.validation import (
    _reject_masked_values,
    _snapshot_scalar_arrays,
)

PUBLICATION_PROFILE = "landclimii-2016-release-source-v1"
SINGLE_SITE_DELTA_PROFILE = "reveals-single-site-delta-v1"
PUBLICATION_REVISION = "57ead2e2fcc493d099be4e5a3092fc396e1c3d3a"
PUBLICATION_LIMITATIONS = (
    "single_site_ppe_diagonal_preserves_source_operator_order",
    "single_site_se_depends_on_taxon_order_in_source",
    "multisite_bootstrap_does_not_propagate_ppe_covariance",
    "bootstrap_mean_is_ratio_of_accumulated_unclosed_productivity_adjusted_cover",
    "lake_gamma_expression_has_unresolved_author_source_comment",
    "source_agreement_does_not_certify_independent_vegetation_accuracy",
)


@dataclass(frozen=True, slots=True)
class PublicationRevealsConfig:
    """One historical GPM profile; time support must be named explicitly.

    This profile always uses 1000 explicit site-bootstrap draws, matching the
    release. The caller supplies BP bin edges and their preprocessing identity;
    an author-archive bin label is not evidence of the paper's time support.
    """

    time_bin_profile: str
    wind_speed_m_s: float = 3.0
    regional_extent_m: float = 100_000.0
    profile: str = PUBLICATION_PROFILE

    def __post_init__(self) -> None:
        """Validate the source profile, time-bin identity and positive parameters."""
        if self.profile not in (PUBLICATION_PROFILE, SINGLE_SITE_DELTA_PROFILE):
            raise ValidationError("Unsupported publication REVEALS profile")
        if (
            not isinstance(self.time_bin_profile, str)
            or not self.time_bin_profile.strip()
        ):
            raise ValidationError(
                "A nonempty time-bin preprocessing profile is required"
            )
        for name in ("wind_speed_m_s", "regional_extent_m"):
            value = getattr(self, name)
            if (
                isinstance(value, (bool, np.bool_))
                or not isinstance(value, Real)
                or not np.isfinite(float(value))
                or value <= 0
            ):
                raise ValidationError(f"{name} must be positive and finite")


def _identifiers(values: tuple[str, ...], name: str) -> tuple[str, ...]:
    """Require nonempty unique string identities while preserving their order."""
    result = tuple(values)
    if not result or any(
        not isinstance(value, str) or not value.strip() for value in result
    ):
        raise ValidationError(f"{name} must contain nonempty string identifiers")
    if len(set(result)) != len(result):
        raise ValidationError(f"{name} must be unique")
    return result


def _array(value: object, name: str, shape: tuple[int, ...]) -> np.ndarray:
    """Own a read-only numeric array of the required shape.

    Integer input above the exact binary64 conversion range is refused; callers
    validate its domain and missing-value semantics separately.
    """
    _reject_masked_values(value, name)
    allowed_root: tuple[type, ...] = (
        ()
        if name in {"counts", "bin_bounds_bp"}
        else (pd.DataFrame, pd.Series, pd.Index)
    )
    reject_embedded_labels(value, name=name, allowed_root=allowed_root)
    pandas_source = type(value) in (
        pd.DataFrame,
        pd.Series,
        pd.Index,
        pd.RangeIndex,
        pd.arrays.IntegerArray,
    )
    source = (
        cast(Any, value).to_numpy(dtype=object, copy=True) if pandas_source else value
    )
    snapshot, inspectable = _snapshot_uncertainty(source, shape)
    if inspectable:
        cells = _snapshot_scalar_arrays(
            list(np.asarray(snapshot, dtype=object).flat), name
        )
        for item in cells:
            if isinstance(item, (bool, np.bool_)):
                raise ValidationError(
                    f"{name} must contain numeric values, not coerced strings or booleans"
                )
            if isinstance(item, int):
                if type(item).__float__ is not int.__float__:
                    raise ValidationError(
                        f"{name} has an unsupported integer conversion"
                    )
                item = int.__int__(item)
            if isinstance(item, np.integer) and type(item) is not item.dtype.type:
                raise ValidationError(f"{name} has an unsupported integer conversion")
            if isinstance(item, (int, np.integer)) and abs(int(item)) > 2**53 - 1:
                raise ValidationError(
                    f"{name} integer values exceed exact count/radius conversion support"
                )
    original = np.asarray(value if pandas_source or not inspectable else snapshot)
    if original.dtype.kind not in "iuf":
        raise ValidationError(
            f"{name} must contain numeric values, not coerced strings or booleans"
        )
    if original.dtype.kind in "iu" and np.any(
        np.abs(original.astype(object)) > 2**53 - 1
    ):
        raise ValidationError(
            f"{name} integer values exceed exact count/radius conversion support"
        )
    if pandas_source and inspectable:
        detached = cast(np.ndarray, snapshot)
        for index in np.ndindex(detached.shape):
            if cast(Any, detached[index]) is pd.NA:
                detached[index] = np.nan
        original = detached
    result = np.array(original, dtype=float, copy=True)
    if result.shape != shape:
        raise ValidationError(f"{name} must have shape {shape}")
    result.setflags(write=False)
    return result


@dataclass(frozen=True, slots=True)
class MultisiteRevealsInput:
    """Owned arrays with site/bin/taxon axes and explicit missing support.

    Counts use counts, radii use metres, fall speeds use metres/second and PPEs
    are dimensionless ratios. Bin bounds are [younger, older] calendar years BP
    (1950 CE). Unavailable site/bin cells must contain NaN counts and radius plus
    None basin type; they cannot silently become zero-count observations.
    Labeled site/bin matrices are aligned by both identities; positional arrays
    retain their supplied axis order. This does not authenticate source geometry.
    """

    site_ids: tuple[str, ...]
    bin_ids: tuple[str, ...]
    taxon_ids: tuple[str, ...]
    counts: np.ndarray
    availability: np.ndarray
    basin_radius_m: np.ndarray
    basin_type: np.ndarray
    bin_bounds_bp: np.ndarray
    ppe: np.ndarray
    ppe_covariance: np.ndarray
    fall_speed_m_s: np.ndarray

    def __post_init__(self) -> None:
        """Enforce site/bin/taxon shapes, missing support and method units.

        Available cells require nonnegative integral counts and basin radii;
        unavailable cells retain NaN counts/radii. PPE covariance must be
        symmetric and positive semidefinite to a 1e-12 tolerance in correlation
        units; nonzero covariance for zero variance or lost correlation refuses.
        This numerical admission is not a proof of positive semidefiniteness.
        BP bins must not overlap.
        """
        for name in ("site_ids", "bin_ids", "taxon_ids"):
            object.__setattr__(self, name, _identifiers(getattr(self, name), name))
        sites, bins, taxa = len(self.site_ids), len(self.bin_ids), len(self.taxon_ids)
        for name, shape in (
            ("counts", (sites, bins, taxa)),
            ("basin_radius_m", (sites, bins)),
            ("bin_bounds_bp", (bins, 2)),
            ("ppe", (taxa,)),
            ("ppe_covariance", (taxa, taxa)),
            ("fall_speed_m_s", (taxa,)),
        ):
            source = getattr(self, name)
            if name == "basin_radius_m":
                source = align_site_bin_matrix(
                    source, name=name, sites=self.site_ids, bins=self.bin_ids
                )
            if name in {"ppe", "ppe_covariance", "fall_speed_m_s"}:
                source = align_taxon_parameter(source, name=name, taxa=self.taxon_ids)
            object.__setattr__(self, name, _array(source, name, shape))
        availability = align_site_bin_matrix(
            self.availability,
            name="availability",
            sites=self.site_ids,
            bins=self.bin_ids,
        )
        basin_type = align_site_bin_matrix(
            self.basin_type, name="basin_type", sites=self.site_ids, bins=self.bin_ids
        )
        reject_embedded_labels(
            availability, name="availability", allowed_root=(pd.DataFrame,)
        )
        reject_embedded_labels(
            basin_type, name="basin_type", allowed_root=(pd.DataFrame,)
        )
        _reject_masked_values(availability, "availability")
        _reject_masked_values(basin_type, "basin_type")
        available = np.array(availability, copy=True)
        if available.dtype != bool or available.shape != (sites, bins):
            raise ValidationError("availability must be a boolean [sites,bins] matrix")
        types = np.array(basin_type, dtype=object, copy=True)
        if types.shape != (sites, bins):
            raise ValidationError("basin_type must have shape [sites,bins]")
        if any(value not in ("lake", "peatland") for value in types[available]):
            raise ValidationError(
                "Available basin_type values must be lake or peatland"
            )
        if any(value is not None for value in types[~available]):
            raise ValidationError("Unavailable basin_type values must be None")
        available.setflags(write=False)
        types.setflags(write=False)
        object.__setattr__(self, "availability", available)
        object.__setattr__(self, "basin_type", types)
        observed = self.counts[available]
        if (
            not np.isfinite(observed).all()
            or np.any(observed < 0)
            or np.any(observed != np.floor(observed))
            or np.any(observed.sum(axis=-1) <= 0)
        ):
            raise ValidationError(
                "Available pollen observations require nonnegative integer counts with positive totals"
            )
        if not np.isnan(self.counts[~available]).all():
            raise ValidationError(
                "Unavailable pollen observations must be NaN, not zeros"
            )
        if not np.isnan(self.basin_radius_m[~available]).all():
            raise ValidationError("Unavailable basin radii must be NaN")
        if not np.isfinite(self.basin_radius_m[available]).all() or np.any(
            self.basin_radius_m[available] <= 0
        ):
            raise ValidationError("Available basin radii must be positive and finite")
        for name in ("ppe", "fall_speed_m_s"):
            values = getattr(self, name)
            if not np.isfinite(values).all() or np.any(values <= 0):
                raise ValidationError(f"{name} must be positive and finite")
        covariance_error = covariance_validation_error(self.ppe_covariance)
        if covariance_error is not None:
            raise ValidationError(f"PPE covariance must be {covariance_error}")
        bounds = self.bin_bounds_bp
        if not np.isfinite(bounds).all() or np.any(bounds[:, 0] >= bounds[:, 1]):
            raise ValidationError("BP bin bounds need finite younger < older")
        if np.any(bounds[1:, 0] < bounds[:-1, 1]):
            raise ValidationError("BP bins must be ordered without overlap")


PUBLICATION_ARCHIVE_SHA256 = (
    "cd6cc688e6c44dd61d0ed038f53d118f4aade0696c37dc6174d613a38097bb38"
)
PUBLICATION_SOURCE_SHA256 = (
    "7675b6e615cddba328bad506692b3a6a31e00d9273cef5ad4641a1737fddfd87"
)
