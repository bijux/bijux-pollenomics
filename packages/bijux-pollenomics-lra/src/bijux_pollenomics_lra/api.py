"""Api for the LRA engine."""

from __future__ import annotations

from typing import Any

from bijux_pollenomics_lra.models.configuration import (
    BasinType,
    DistanceWeighting,
    ForwardConfig,
    LoveConfig,
    LoveMethod,
    LRAConfig,
    OptimizedLoveProfile,
    RegionalDrawLoveConfig,
    RevealsConfig,
    RevealsDrawPrecision,
)
from bijux_pollenomics_lra.models.errors import (
    ConvergenceError,
    LRAError,
    ValidationError,
)
from bijux_pollenomics_lra.models.observation import PollenObservationDraws
from bijux_pollenomics_lra.models.pairing_requirements import (
    validate_joint_ppe_context,
    validate_joint_ppe_values,
)
from bijux_pollenomics_lra.models.publication import (
    MultisiteRevealsInput,
    PublicationRevealsConfig,
)
from bijux_pollenomics_lra.models.regional_draw_requirements import (
    validate_analytical_regional_draw_requirement,
)
from bijux_pollenomics_lra.models.regional_draw_source import (
    RegionalCoverDrawSource,
    publication_bin_bounds_sha256,
)
from bijux_pollenomics_lra.models.results import (
    ForwardResult,
    LoveResult,
    LRAResult,
    LRASeriesResult,
    MultisiteRevealsResult,
    PreparedForwardInputs,
    RevealsResult,
)
from bijux_pollenomics_lra.models.series_coordinates import (
    SeriesCoordinateAxis,
    SeriesCoordinateContract,
)
from bijux_pollenomics_lra.models.spatial_support import RadialSupportContract
from bijux_pollenomics_lra.models.validation import (
    LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE,
)
from bijux_pollenomics_lra.provenance.typed_identity import (
    typed_sha256_object as typed_scientific_input_sha256,
)
from bijux_pollenomics_lra.reconstruction.fixed_site_covariance import (
    FixedSiteCovariance,
    fixed_site_cover_covariance,
)
from bijux_pollenomics_lra.reconstruction.forward import forward_deposition
from bijux_pollenomics_lra.reconstruction.joint_fixed_site_covariance import (
    ConditionalResultInput,
    CountSupport,
    JointFixedSiteCovariance,
    joint_fixed_site_covariance,
)
from bijux_pollenomics_lra.reconstruction.likelihood.homogeneous_likelihood import (
    HomogeneousLikelihoodFit,
    fit_homogeneous_likelihood,
)
from bijux_pollenomics_lra.reconstruction.likelihood.shared_ppe_likelihood import (
    SharedPpeLikelihoodResult,
    fit_shared_ppe_likelihood,
)
from bijux_pollenomics_lra.reconstruction.uncertainty.homogeneous_counting import (
    HomogeneousCountingSet,
    homogeneous_two_taxon_counting_set,
)
from bijux_pollenomics_lra.reconstruction.uncertainty.joint_aliquot_covariance import (
    AliquotCountInput,
    AliquotResultInput,
    JointAliquotCovariance,
    joint_aliquot_covariance,
)
from bijux_pollenomics_lra.reconstruction.uncertainty.joint_site_draws import (
    JointSiteDrawResult,
    joint_site_cover_draws,
)
from bijux_pollenomics_lra.reconstruction.uncertainty.two_taxon_counting import (
    TwoTaxonCountingInterval,
    fixed_two_taxon_counting_interval,
)
from bijux_pollenomics_lra.workflows.forward import prepare_forward_inputs
from bijux_pollenomics_lra.workflows.local import (
    run_love,
    run_love_from_regional_draws,
)
from bijux_pollenomics_lra.workflows.multisite import run_reveals_multisite
from bijux_pollenomics_lra.workflows.observation import sample_pollen_observations
from bijux_pollenomics_lra.workflows.paired import run_lra
from bijux_pollenomics_lra.workflows.regional import run_reveals
from bijux_pollenomics_lra.workflows.series import run_lra_series


def extension_descriptor() -> dict[str, Any]:
    """Return the optional-extension descriptor for host registration."""
    from bijux_pollenomics_lra.version import NUMERICAL_BACKEND, __version__

    return {
        "schema_version": "1.0.0",
        "distribution": "bijux-pollenomics-lra",
        "import_package": "bijux_pollenomics_lra",
        "version": __version__,
        "python": ">=3.11,<4",
        "numerical_backend": NUMERICAL_BACKEND,
        "python_api": "bijux_pollenomics_lra.api",
        "license": "GPL-2.0-or-later",
        "integration_mode": "optional-separate-distribution",
        "capabilities": [
            "lra.reveals.regional",
            "lra.supplied-pollen.fixed-total-counts-v1",
            "lra.supplied-pollen.percentage-composition-v1",
            "lra.paired.supplied-pollen-contracts-v1",
            "lra.reveals.regional.unrounded-v1",
            "lra.reveals.multisite.publication-source",
            "lra.reveals.single-site.delta-publication-v1",
            "lra.reveals.multisite.fixed-site-delta-covariance",
            "lra.reveals.multisite.joint-fixed-site-delta-covariance",
            "lra.reveals.multisite.joint-aliquot-delta-covariance",
            "lra.reveals.multisite.joint-site-count-ppe-draws",
            "lra.love.analytical",
            "lra.love.optimized.unrounded-output-v1",
            "lra.love.ordered-ring-id-v1",
            "lra.love.analytical.shared-local-repeat-v1",
            "lra.paired.caller-shared-ppe-repeat-v1",
            "lra.paired.declared-radial-support-v1",
            "lra.love.analytical.fall-speed-profile."
            + LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE,
            "lra.love.analytical.multisite-cover-draws.landclimii-2016-v1",
            "lra.love.analytical.multisite-cover-draws.parameter-identity-v1",
            "lra.love.optimized",
            "lra.love.optimized." + OptimizedLoveProfile.RING_TAXON_PRESERVING.value,
            "lra.love.optimized." + OptimizedLoveProfile.ORDERED_RADIAL_PARTITION.value,
            "lra.love.analytical.ordered-radial-partition-v1",
            "lra.series.exact-coordinate",
            "lra.series.coordinate-bound-pollen-contracts-v1",
            "lra.series.declared-coordinate-compatibility-v1",
            "lra.series.coordinate-seed.rational-sha256-v1",
            "lra.forward.homogeneous-local",
            "lra.love.homogeneous-fixed-input-likelihood",
            "lra.love.homogeneous-shared-ppe-conditional-draws",
            "lra.forward.prepare-target-geometry",
            "lra.observation.conditional-multinomial",
            "lra.reveals.two-taxon.fixed-response-binomial-interval",
            "lra.love.two-taxon.fixed-background-binomial-set",
        ],
        "extension_group": "bijux_pollenomics.extensions",
        "extension_name": "lra",
        "extension_target": "bijux_pollenomics_lra.api:extension_descriptor",
    }


__all__ = [
    "typed_scientific_input_sha256",
    "validate_joint_ppe_context",
    "validate_joint_ppe_values",
    "validate_analytical_regional_draw_requirement",
    "AliquotCountInput",
    "AliquotResultInput",
    "JointAliquotCovariance",
    "joint_aliquot_covariance",
    "BasinType",
    "ConvergenceError",
    "ConditionalResultInput",
    "CountSupport",
    "DistanceWeighting",
    "ForwardConfig",
    "ForwardResult",
    "FixedSiteCovariance",
    "HomogeneousLikelihoodFit",
    "LRAConfig",
    "LRAError",
    "LRAResult",
    "LRASeriesResult",
    "JointSiteDrawResult",
    "JointFixedSiteCovariance",
    "LoveConfig",
    "LoveMethod",
    "OptimizedLoveProfile",
    "LoveResult",
    "MultisiteRevealsInput",
    "MultisiteRevealsResult",
    "RadialSupportContract",
    "RegionalCoverDrawSource",
    "RegionalDrawLoveConfig",
    "PollenObservationDraws",
    "PreparedForwardInputs",
    "PublicationRevealsConfig",
    "RevealsConfig",
    "RevealsDrawPrecision",
    "RevealsResult",
    "SharedPpeLikelihoodResult",
    "SeriesCoordinateAxis",
    "SeriesCoordinateContract",
    "ValidationError",
    "TwoTaxonCountingInterval",
    "HomogeneousCountingSet",
    "homogeneous_two_taxon_counting_set",
    "fixed_two_taxon_counting_interval",
    "extension_descriptor",
    "forward_deposition",
    "fixed_site_cover_covariance",
    "fit_homogeneous_likelihood",
    "fit_shared_ppe_likelihood",
    "joint_site_cover_draws",
    "joint_fixed_site_covariance",
    "prepare_forward_inputs",
    "publication_bin_bounds_sha256",
    "run_love",
    "run_love_from_regional_draws",
    "run_lra",
    "run_lra_series",
    "run_reveals",
    "run_reveals_multisite",
    "sample_pollen_observations",
]
