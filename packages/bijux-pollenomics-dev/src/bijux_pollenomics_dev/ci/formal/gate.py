"""Execute the same Lean build, audits and scientific consumers locally and in CI."""

from __future__ import annotations

import argparse
import ast
from collections.abc import Callable, Mapping
from concurrent.futures import FIRST_EXCEPTION, ThreadPoolExecutor, wait
from dataclasses import dataclass
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from xml.etree import ElementTree

from bijux_pollenomics_dev.ci.formal import dependency_graph
from bijux_pollenomics_dev.ci.formal.axioms import check
from bijux_pollenomics_dev.ci.formal.consumer_shards import MAX_EXPERIMENTAL_WORKERS

ROOT = Path(__file__).resolve().parents[6]
PIN = "leanprover/lean4:v4.28.0"
LEAN_STRICT_FLAGS = ("-DwarningAsError=true", "-Dlinter.unusedVariables=true")
LEAN_BATCH_WORKERS = 2


@dataclass(frozen=True)
class Audit:
    """Identify a named theorem audit and its output log."""

    path: str
    theorem: str
    log: str


AUDITS = (
    Audit(
        "Tests/Propagation/JointAgeWitnessAudit.lean",
        "Pollenomics.JointAge.witness_iff",
        "joint-age-witness-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/JointAgeMiddleAudit.lean",
        "Pollenomics.JointAge.middleAge",
        "joint-age-middle-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/JointAgeCensusAudit.lean",
        "Pollenomics.JointAge.census_sound",
        "joint-age-census-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/JointAgeRequestAudit.lean",
        "Pollenomics.JointAge.request_sound",
        "joint-age-request-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/SpatialSeparationSoundAudit.lean",
        "Pollenomics.SpatialSeparation.check_sound",
        "spatial-separation-sound-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/SpatialSeparationOptimalAudit.lean",
        "Pollenomics.SpatialSeparation.checked_optimal",
        "spatial-separation-optimal-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/SharedProductivityAudit.lean",
        "Pollenomics.SharedProductivity.check_sound",
        "shared-productivity-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/SharedProductivityExclusionAudit.lean",
        "Pollenomics.SharedProductivity.excludes",
        "shared-productivity-exclusion-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/SharedProductivityDenominatorAudit.lean",
        "Pollenomics.SharedProductivity.checked_upper_denominator",
        "shared-productivity-denominator-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/SharedTransportAudit.lean",
        "Pollenomics.TransportObstruction.check_sound",
        "shared-transport-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/SharedTransportRatioAudit.lean",
        "Pollenomics.TransportObstruction.shared_ratio",
        "shared-transport-ratio-axioms.txt",
    ),
    Audit(
        "Tests/Data/CerealScreenCensusAudit.lean",
        "Pollenomics.CerealScreen.checked_census",
        "cereal-screen-census-axioms.txt",
    ),
    Audit(
        "Tests/Data/CerealScreenIntegerCovarianceAudit.lean",
        "Pollenomics.CerealScreen.checked_integer_covariances",
        "cereal-screen-integer-covariance-axioms.txt",
    ),
    Audit(
        "Tests/Data/CerealScreenRepresentedCovarianceAudit.lean",
        "Pollenomics.CerealScreen.represented_covariance_bounds",
        "cereal-screen-represented-covariance-axioms.txt",
    ),
    Audit(
        "Tests/Data/CerealScreenStabilityAudit.lean",
        "Pollenomics.CerealScreen.checked_stability",
        "cereal-screen-checked-stability-axioms.txt",
    ),
    Audit(
        "Tests/Data/CerealScreenMasksAudit.lean",
        "Pollenomics.CerealScreen.checked_masks",
        "cereal-screen-checked-masks-axioms.txt",
    ),
    Audit(
        "Tests/Data/CerealScreenCovarianceBoundsAudit.lean",
        "Pollenomics.CerealScreen.covariance_bounds",
        "cereal-screen-covariance-bounds-axioms.txt",
    ),
    Audit(
        "Tests/Data/CerealScreenCovarianceEndpointsAudit.lean",
        "Pollenomics.CerealScreen.covariance_endpoints",
        "cereal-screen-covariance-endpoints-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/SwedishFigureWeightedGainAudit.lean",
        "Pollenomics.SwedishFigureBounds.weighted_gain_bound",
        "swedish-figure-weighted-gain-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/SwedishFigureSkaneAudit.lean",
        "Pollenomics.SwedishFigureBounds.skane_full",
        "swedish-figure-skane-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/SwedishFigureSmalandAudit.lean",
        "Pollenomics.SwedishFigureBounds.smaland_full",
        "swedish-figure-smaland-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/SwedishFigurePerturbationAudit.lean",
        "Pollenomics.SwedishFigureBounds.row_perturbation",
        "swedish-figure-perturbation-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/SwedishFigureWeightAudit.lean",
        "Pollenomics.SwedishFigureBounds.weight_check_floor",
        "swedish-figure-weight-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/SwedishFigureSourceAudit.lean",
        "Pollenomics.SwedishFigureBounds.source_check_sound",
        "swedish-figure-source-axioms.txt",
    ),
    Audit(
        "Tests/Data/SwedishPollenPhaseCutAudit.lean",
        "Pollenomics.SwedishPollenPhase.checked_phase_cut",
        "swedish-pollen-phase-cut-axioms.txt",
    ),
    Audit(
        "Tests/Data/SwedishPollenPhaseCoverageAudit.lean",
        "Pollenomics.SwedishPollenPhase.checked_phase",
        "swedish-pollen-phase-coverage-axioms.txt",
    ),
    Audit(
        "Tests/Data/SwedishPollenPhaseSamplesAudit.lean",
        "Pollenomics.SwedishPollenPhase.checked_all_samples",
        "swedish-pollen-phase-samples-axioms.txt",
    ),
    Audit(
        "Tests/Data/SwedishPollenPhaseIncreaseAudit.lean",
        "Pollenomics.SwedishPollenPhase.positive_sign_sound",
        "swedish-pollen-phase-increase-axioms.txt",
    ),
    Audit(
        "Tests/Data/SwedishPollenPhaseDecreaseAudit.lean",
        "Pollenomics.SwedishPollenPhase.negative_sign_sound",
        "swedish-pollen-phase-decrease-axioms.txt",
    ),
    Audit(
        "Tests/Data/OwnerIncidenceBoundAudit.lean",
        "Pollenomics.ConditionalOwnerIncidence.certified_incidence_bound",
        "owner-incidence-bound-axioms.txt",
    ),
    Audit(
        "Tests/Data/OwnerIncidenceModelAudit.lean",
        "Pollenomics.ConditionalOwnerIncidence.bounded_owner_incidence",
        "owner-incidence-model-axioms.txt",
    ),
    Audit(
        "Tests/Data/OwnerIncidenceRowsAudit.lean",
        "Pollenomics.ConditionalOwnerIncidence.row_representation",
        "owner-incidence-rows-axioms.txt",
    ),
    Audit(
        "Tests/Data/OwnerIncidenceGroupsAudit.lean",
        "Pollenomics.ConditionalOwnerIncidence.valid_groups_sound",
        "owner-incidence-groups-axioms.txt",
    ),
    Audit(
        "Tests/Data/OwnerIncidenceLossAudit.lean",
        "Pollenomics.ConditionalOwnerIncidence.group_loss_sound",
        "owner-incidence-loss-axioms.txt",
    ),
    Audit(
        "Tests/Data/OwnerIncidenceEqualityAudit.lean",
        "Pollenomics.ConditionalOwnerIncidence.owner_forgetting_equality_sound",
        "owner-incidence-equality-axioms.txt",
    ),
    Audit(
        "Tests/Data/OwnerIncidenceCoarseningAudit.lean",
        "Pollenomics.ConditionalOwnerIncidence.coarsening_exact",
        "owner-incidence-coarsening-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/BusBinomialLawAudit.lean",
        "Pollenomics.BusBinomial.law_is_independent_tree",
        "bus-binomial-law-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/BusBinomialCheckAudit.lean",
        "Pollenomics.BusBinomial.check_sound",
        "bus-binomial-check-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/WaldCoverageBinomialZeroAudit.lean",
        "Pollenomics.WaldCoverage.binomial_zero",
        "reveals-wald-binomial-zero-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/WaldCoverageZeroCheckAudit.lean",
        "Pollenomics.WaldCoverage.zeroCheck_sound",
        "reveals-wald-zero-check-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/WaldCoverageMomentCheckAudit.lean",
        "Pollenomics.WaldCoverage.momentCheck_sound",
        "reveals-wald-moment-check-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/WaldCoverageShiftedSquareAudit.lean",
        "Pollenomics.WaldCoverage.shifted_square_lower",
        "reveals-wald-shifted-square-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/DenominatorEnvelopePassAudit.lean",
        "Pollenomics.DenominatorEnvelope.passCheck_sound",
        "denominator-envelope-pass-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/DenominatorEnvelopeFailAudit.lean",
        "Pollenomics.DenominatorEnvelope.failCheck_sound",
        "denominator-envelope-fail-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/DenominatorEnvelopeStepAudit.lean",
        "Pollenomics.DenominatorEnvelope.stepCheck_sound",
        "denominator-envelope-step-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/DeletionFiniteWeightingAudit.lean",
        "Pollenomics.OwnerDeletion.finite_mass_weighting",
        "deletionfiniteweighting-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/DeletionSelectedOneAudit.lean",
        "Pollenomics.OwnerDeletion.selected_one",
        "deletionselectedone-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/DeletionSelectedAllAudit.lean",
        "Pollenomics.OwnerDeletion.selected_all",
        "deletionselectedall-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/DeletionOtherUnchangedAudit.lean",
        "Pollenomics.OwnerDeletion.other_unchanged",
        "deletionotherunchanged-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/DeletionCrossProductAudit.lean",
        "Pollenomics.OwnerDeletion.deletion_cross_product",
        "deletioncrossproduct-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/DeletionEqualShareAudit.lean",
        "Pollenomics.OwnerDeletion.equal_share_invariant",
        "deletionequalshare-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/DeletionMassWeightingAudit.lean",
        "Pollenomics.OwnerDeletion.mass_weighting_term",
        "deletionmassweighting-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/DeletionCheckedAudit.lean",
        "Pollenomics.OwnerDeletion.check_sound",
        "deletionchecked-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/GroupedSimplexGroupAudit.lean",
        "Pollenomics.GroupedSimplex.feasible_iff_witness",
        "grouped-simplex-group-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/GroupedSimplexJointAudit.lean",
        "Pollenomics.GroupedSimplex.joint_partition_iff",
        "grouped-simplex-joint-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/GroupedSimplexCheckAudit.lean",
        "Pollenomics.GroupedSimplex.check_sound",
        "grouped-simplex-check-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/IndependentSampleAgesAudit.lean",
        "Pollenomics.OnsetLag.independent_sample_ages",
        "independentsampleages-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/OnsetLagSoundAudit.lean",
        "Pollenomics.OnsetLag.check_sound",
        "onsetlagsound-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/OnsetLagReversalAudit.lean",
        "Pollenomics.OnsetLag.checked_reversal",
        "onsetlagreversal-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/OnsetLagGuaranteeAudit.lean",
        "Pollenomics.OnsetLag.checked_guarantee",
        "onsetlagguarantee-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/OnsetLagBatchAudit.lean",
        "Pollenomics.OnsetLag.batch_sound",
        "onsetlagbatch-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/TwoTaxonCountBiasPositiveAudit.lean",
        "Pollenomics.TwoTaxonCountBiasWitness.binomial_bias_nonnegative_exists",
        "reveals-count-bias-nonnegative-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/TwoTaxonCountBiasNegativeAudit.lean",
        "Pollenomics.TwoTaxonCountBiasWitness.binomial_bias_nonpositive_exists",
        "reveals-count-bias-nonpositive-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialOrderAudit.lean",
        "Pollenomics.RadialOrder.check_sound",
        "ring-cumulative-order-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialOrderBatchAudit.lean",
        "Pollenomics.RadialOrder.batch_sound",
        "ring-cumulative-order-batch-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/PairedOutcomeAudit.lean",
        "Pollenomics.PairedOutcome.check_sound",
        "paired-outcome-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AnchorShareRefinedAudit.lean",
        "Pollenomics.AnchorShare.refined_scale",
        "anchor-share-refined-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AnchorShareRationalAudit.lean",
        "Pollenomics.AnchorShare.rational_pair_bounds",
        "anchor-share-rational-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AnchorShareAudit.lean",
        "Pollenomics.AnchorShare.check_sound",
        "anchor-share-axioms.txt",
    ),
    Audit(
        "Tests/Data/DistanceIntervalsCheckAudit.lean",
        "Pollenomics.DistanceIntervals.check_sound",
        "distance-intervals-check-axioms.txt",
    ),
    Audit(
        "Tests/Data/DistanceIntervalsPermutationAudit.lean",
        "Pollenomics.DistanceIntervals.candidates_permutation",
        "distance-intervals-permutation-axioms.txt",
    ),
    Audit(
        "Tests/Data/DistanceIntervalsUniquePermutationAudit.lean",
        "Pollenomics.DistanceIntervals.unique_permutation",
        "distance-intervals-unique-permutation-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RidgeResidualCheckAudit.lean",
        "Pollenomics.RidgeResidual.check_sound",
        "ridge-residual-check-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RidgeResidualQuadraticAudit.lean",
        "Pollenomics.RidgeResidual.quadratic_lower",
        "ridge-residual-quadratic-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RidgeResidualUniqueAudit.lean",
        "Pollenomics.RidgeResidual.unique_solution",
        "ridge-residual-unique-axioms.txt",
    ),
    Audit(
        "Tests/Data/PointCoincidenceCheckAudit.lean",
        "Pollenomics.PointCoincidence.check_sound",
        "point-coincidence-check-axioms.txt",
    ),
    Audit(
        "Tests/Data/PointCoincidencePermutationAudit.lean",
        "Pollenomics.PointCoincidence.permutation",
        "point-coincidence-permutation-axioms.txt",
    ),
    Audit(
        "Tests/Data/PointCoincidenceMinimumAudit.lean",
        "Pollenomics.PointCoincidence.coincident_is_nearest",
        "point-coincidence-minimum-axioms.txt",
    ),
    Audit(
        "Tests/Time/IntervalWinnersCheckAudit.lean",
        "Pollenomics.IntervalWinners.check_sound",
        "interval-winners-check-axioms.txt",
    ),
    Audit(
        "Tests/Time/IntervalWinnersPermutationAudit.lean",
        "Pollenomics.IntervalWinners.rivals_permutation",
        "interval-winners-permutation-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadGroupedCreditIdsAudit.lean",
        "Pollenomics.SeadGroupedCredit.source_grouped_ids_total",
        "sead-grouped-credit-ids-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadGroupedCreditAudit.lean",
        "Pollenomics.SeadGroupedCredit.groupedCheck_sound",
        "sead-grouped-credit-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadGroupedCreditTotalAudit.lean",
        "Pollenomics.SeadGroupedCredit.source_grouped_total",
        "sead-grouped-credit-total-axioms.txt",
    ),
    Audit(
        "Tests/Source/Sead/SourceKeyRangesCanonicalEncodingAudit.lean",
        "Pollenomics.SeadRanges.canonical_encode",
        "sead-source-key-ranges-canonical-encoding-axioms.txt",
    ),
    Audit(
        "Tests/Source/Sead/SourceKeyRangesCanonicalCodecAudit.lean",
        "Pollenomics.SeadRanges.encode_decode_canonical",
        "sead-source-key-ranges-canonical-codec-axioms.txt",
    ),
    Audit(
        "Tests/Source/Sead/SourceKeyRangesRoundtripAudit.lean",
        "Pollenomics.SeadRanges.decode_encode",
        "sead-source-key-ranges-roundtrip-axioms.txt",
    ),
    Audit(
        "Tests/Source/Sead/SourceKeyRangesCodecAudit.lean",
        "Pollenomics.SeadRanges.codecCheck_sound",
        "sead-source-key-ranges-codec-axioms.txt",
    ),
    Audit(
        "Tests/Source/Sead/SourceKeyRangesOrderAudit.lean",
        "Pollenomics.SeadRanges.checked_roster_nodup",
        "sead-source-key-ranges-order-axioms.txt",
    ),
    Audit(
        "Tests/Source/Sead/SourceKeyRangesPositiveAudit.lean",
        "Pollenomics.SeadRanges.checked_roster_positive",
        "sead-source-key-ranges-positive-axioms.txt",
    ),
    Audit(
        "Tests/Source/Sead/SourceKeyRangesAudit.lean",
        "Pollenomics.SeadRanges.checked_membership_and_length",
        "sead-source-key-ranges-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ObservedRoundoffAudit.lean",
        "Pollenomics.ObservedRoundoff.check_sound",
        "observed-roundoff-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RepresentedMixtureAudit.lean",
        "Pollenomics.RepresentedMixture.check_sound",
        "represented-mixture-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/PointwiseCommandResidualAudit.lean",
        "evaluateResidual_sound",
        "pointwise-command-residual-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/PointwiseCommandPointwiseAudit.lean",
        "evaluatePointwise_sound",
        "pointwise-command-field-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/PointwiseResidualAudit.lean",
        "Pollenomics.RadialDiscriminant.checkFieldResidual_sound",
        "pointwise-residual-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialDiscriminantIdentityAudit.lean",
        "Pollenomics.RadialDiscriminant.radial_discriminant",
        "radial-discriminant-identity-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialDiscriminantDenominatorAudit.lean",
        "Pollenomics.RadialDiscriminant.field_denominator_positive",
        "radial-discriminant-denominator-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialDiscriminantEndpointsAudit.lean",
        "Pollenomics.RadialDiscriminant.field_anchor_endpoints",
        "radial-discriminant-endpoints-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialDiscriminantCandidateAudit.lean",
        "Pollenomics.RadialDiscriminant.checkFieldCandidate_sound",
        "radial-discriminant-candidate-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialFieldEnclosureAudit.lean",
        "Pollenomics.RadialFieldOrder.checked_planar_mean_enclosure",
        "radial-field-enclosure-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialFieldBoundsAudit.lean",
        "Pollenomics.RadialFieldOrder.checkMeanBounds_sound",
        "radial-field-bounds-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialAnchorGeometryBoundsAudit.lean",
        "Pollenomics.RadialRootEnclosure.checkPlanarBounds_sound",
        "radial-anchor-geometry-bounds-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialAnchorGeometryDirectionAudit.lean",
        "Pollenomics.RadialRootEnclosure.checkPlanarDirection",
        "radial-anchor-geometry-direction-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialAnchorGeometryOffsetAudit.lean",
        "Pollenomics.RadialRootEnclosure.anchor_offset_positive",
        "radial-anchor-geometry-offset-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialAnchorGeometryOppositeAudit.lean",
        "Pollenomics.RadialRootEnclosure.opposite_delta_zero",
        "radial-anchor-geometry-opposite-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialRootSeparationBracketOrderAudit.lean",
        "Pollenomics.RadialRootEnclosure.checkComparisonCandidate_bracket_order",
        "radial-root-separation-bracket-order-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialRootSeparationOutputsAudit.lean",
        "Pollenomics.RadialRootEnclosure.checkComparisonCandidate_outputs",
        "radial-root-separation-outputs-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialRootSeparationPositiveLowerAudit.lean",
        "Pollenomics.RadialRootEnclosure.lower_positive",
        "radial-root-separation-positivelower-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialRootSeparationUpperBoundAudit.lean",
        "Pollenomics.RadialRootEnclosure.upper_ratio_bound",
        "radial-root-separation-upperbound-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialRootSeparationLowerBoundAudit.lean",
        "Pollenomics.RadialRootEnclosure.lower_ratio_bound",
        "radial-root-separation-lowerbound-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialRootSeparationOrderAudit.lean",
        "Pollenomics.RadialRootEnclosure.separated_ratio_order",
        "radial-root-separation-order-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialRootSeparationCandidateAudit.lean",
        "Pollenomics.RadialRootEnclosure.checkComparisonCandidate_sound",
        "radial-root-separation-candidate-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialRootEnclosureSoundAudit.lean",
        "Pollenomics.RadialRootEnclosure.check_sound",
        "radial-root-enclosure-check-sound-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialRootEnclosureIntegerRootAudit.lean",
        "Pollenomics.RadialRootEnclosure.exact_root_in_bracket",
        "radial-root-enclosure-exact-root-in-bracket-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialRootEnclosureRationalRootAudit.lean",
        "Pollenomics.RadialRootEnclosure.rational_root_in_bracket",
        "radial-root-enclosure-rational-root-in-bracket-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialMonotonicityCandidateAudit.lean",
        "Pollenomics.RadialMonotonicity.check_candidate_sound",
        "radial-monotonicity-candidate-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialMonotonicityOrderAudit.lean",
        "Pollenomics.RadialMonotonicity.ordered",
        "radial-monotonicity-ordered-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialMonotonicityRatioAudit.lean",
        "Pollenomics.RadialMonotonicity.radial_ratio_order",
        "radial-monotonicity-radial-ratio-order-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialMonotonicitySoundAudit.lean",
        "Pollenomics.RadialMonotonicity.check_sound",
        "radial-monotonicity-check-sound-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/RadialMonotonicityDirectionAudit.lean",
        "Pollenomics.RadialMonotonicity.checked_anchor_direction",
        "radial-monotonicity-checked-anchor-direction-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/SpatialRefinementCandidateAudit.lean",
        "Pollenomics.SpatialRefinement.checkCandidate_sound",
        "spatial-refinement-candidate-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverMinimaxExecutableWitnessAudit.lean",
        "Pollenomics.ClosedCover.strict_radius_has_executable_witness",
        "closed-cover-strict-radius-has-executable-witness-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverMinimaxCandidateFamiliesAudit.lean",
        "Pollenomics.ClosedCover.candidate_families_checked",
        "closed-cover-candidate-families-checked-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverMinimaxLowerRatioAudit.lean",
        "Pollenomics.ClosedCover.lower_family_ratio",
        "closed-cover-lower-family-ratio-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverMinimaxUpperRatioAudit.lean",
        "Pollenomics.ClosedCover.upper_family_ratio",
        "closed-cover-upper-family-ratio-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverMinimaxLowerToleranceAudit.lean",
        "Pollenomics.ClosedCover.lower_rational_tolerance",
        "closed-cover-lower-rational-tolerance-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverMinimaxUpperToleranceAudit.lean",
        "Pollenomics.ClosedCover.upper_rational_tolerance",
        "closed-cover-upper-rational-tolerance-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverMinimaxEndpointRadiusAudit.lean",
        "Pollenomics.ClosedCover.endpoint_radius_strict",
        "closed-cover-endpoint-radius-strict-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverMinimaxRadiusWitnessAudit.lean",
        "Pollenomics.ClosedCover.strict_radius_has_witness",
        "closed-cover-strict-radius-has-witness-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverMinimaxCheckedWitnessAudit.lean",
        "Pollenomics.ClosedCover.strict_radius_has_checked_witness",
        "closed-cover-strict-radius-has-checked-witness-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverCandidateSoundAudit.lean",
        "Pollenomics.ClosedCover.check_candidate_sound",
        "closed-cover-check-candidate-sound-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverCandidateIdentityAudit.lean",
        "Pollenomics.ClosedCover.checked_candidate_identity",
        "closed-cover-checked-candidate-identity-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverCandidateBoundsAudit.lean",
        "Pollenomics.ClosedCover.checked_candidate_weight_bounds",
        "closed-cover-checked-candidate-weight-bounds-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverRationalUniqueAudit.lean",
        "Pollenomics.ClosedCover.rational_weight_unique",
        "closed-cover-rational-weight-unique-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverCheckedMidpointAudit.lean",
        "Pollenomics.ClosedCover.checked_midpoint_radius",
        "closed-cover-checked-midpoint-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverFamiliesAudit.lean",
        "Pollenomics.ClosedCover.near_families_checked",
        "closed-cover-near-families-checked-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverLowerErrorAudit.lean",
        "Pollenomics.ClosedCover.lower_error",
        "closed-cover-lower-error-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverUpperErrorAudit.lean",
        "Pollenomics.ClosedCover.upper_error",
        "closed-cover-upper-error-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverRadiusAudit.lean",
        "Pollenomics.ClosedCover.radius_lower_bound",
        "closed-cover-radius-lower-bound-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverMidpointAudit.lean",
        "Pollenomics.ClosedCover.midpoint_radius",
        "closed-cover-midpoint-radius-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverLowerTotalAudit.lean",
        "Pollenomics.ClosedCover.near_lower_total",
        "closed-cover-near-lower-total-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverUpperTotalAudit.lean",
        "Pollenomics.ClosedCover.near_upper_total",
        "closed-cover-near-upper-total-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverLowerNumeratorAudit.lean",
        "Pollenomics.ClosedCover.near_lower_numerator",
        "closed-cover-near-lower-numerator-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverUpperNumeratorAudit.lean",
        "Pollenomics.ClosedCover.near_upper_numerator",
        "closed-cover-near-upper-numerator-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverSoundAudit.lean",
        "Pollenomics.ClosedCover.check_sound",
        "closed-cover-sound-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ClosedCoverUniqueAudit.lean",
        "Pollenomics.ClosedCover.weight_unique",
        "closed-cover-unique-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularMaskScaleAudit.lean",
        "Pollenomics.AngularMask.scale_certificate",
        "angular-mask-scale-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularMaskMaximumAudit.lean",
        "Pollenomics.AngularMask.check_optimal",
        "angular-mask-maximum-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularMaskMinimumAudit.lean",
        "Pollenomics.AngularMask.check_minimal",
        "angular-mask-minimum-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/BinaryGroupingAudit.lean",
        "Pollenomics.BinaryGrouping.unique_binary_grouping",
        "binary-grouping-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/BinaryGroupingCheckerAudit.lean",
        "checked_batch_group_unique",
        "binary-grouping-checker-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ConditionalMomentTailAudit.lean",
        "Pollenomics.ConditionalMoment.checked_refined_tail",
        "conditional-moment-tail-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/ConditionalMomentFloorAudit.lean",
        "Pollenomics.ConditionalMoment.checked_floor",
        "conditional-moment-floor-axioms.txt",
    ),
    Audit(
        "Tests/Time/FiniteMomentAudit.lean",
        "Pollenomics.FiniteMoment.checked_finite_below_95",
        "finite-moment-checked-axioms.txt",
    ),
    Audit(
        "Tests/Time/FiniteMomentCenteredAudit.lean",
        "Pollenomics.FiniteMoment.centered",
        "finite-moment-centered-axioms.txt",
    ),
    Audit(
        "Tests/Time/OptionalAgeExtremaAudit.lean",
        "Pollenomics.OptionalAgeExtrema.check_sound",
        "optional-age-extrema-axioms.txt",
    ),
    Audit(
        "Tests/Time/OptionalAgeZeroAudit.lean",
        "Pollenomics.OptionalAgeExtrema.zero_youngest",
        "optional-age-zero-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestCardinalityAudit.lean",
        "Pollenomics.Deepest.bounded_exact",
        "deepest-cardinality-exact-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestCardinalityCheckAudit.lean",
        "Pollenomics.Deepest.boundedCheck_sound",
        "deepest-cardinality-check-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestCardinalityIndexAudit.lean",
        "Pollenomics.Deepest.bounded_index_lt",
        "deepest-cardinality-index-axioms.txt",
    ),
    Audit(
        "Tests/Time/ChronologyCountAudit.lean",
        "Pollenomics.ChronologyCount.check_sound",
        "chronology-count-axioms.txt",
    ),
    Audit(
        "Tests/Time/ChronologySetGraphCountAudit.lean",
        "Pollenomics.ChronologyCount.setGraphCheck_sound",
        "chronology-set-graph-count-axioms.txt",
    ),
    Audit(
        "Tests/Time/ChronologyCountRecurrenceAudit.lean",
        "Pollenomics.ChronologyCount.table_counts_routes",
        "chronology-count-recurrence-axioms.txt",
    ),
    Audit(
        "Tests/Time/ChronologyCountCommandAudit.lean",
        "Pollenomics.ChronologyCount.Command.evaluate_sound",
        "chronology-count-command-axioms.txt",
    ),
    Audit(
        "Tests/Time/ChronologyRankingLeftAudit.lean",
        "Pollenomics.ChronologyScore.strict_left",
        "chronology-ranking-left-axioms.txt",
    ),
    Audit(
        "Tests/Time/ChronologyRankingRightAudit.lean",
        "Pollenomics.ChronologyScore.strict_right",
        "chronology-ranking-right-axioms.txt",
    ),
    Audit(
        "Tests/Time/ChronologyRankingCommandLeftAudit.lean",
        "Pollenomics.ChronologyScore.RankingCommand.left_sound",
        "chronology-ranking-command-left-axioms.txt",
    ),
    Audit(
        "Tests/Time/ChronologyRankingCommandRightAudit.lean",
        "Pollenomics.ChronologyScore.RankingCommand.right_sound",
        "chronology-ranking-command-right-axioms.txt",
    ),
    Audit(
        "Tests/Time/ChronologyTraceLowerAudit.lean",
        "Pollenomics.ChronologyScore.lower_exact",
        "chronology-trace-lower-axioms.txt",
    ),
    Audit(
        "Tests/Time/ChronologyTraceUpperAudit.lean",
        "Pollenomics.ChronologyScore.upper_exact",
        "chronology-trace-upper-axioms.txt",
    ),
    Audit(
        "Tests/Time/ChronologyTraceCommandLowerAudit.lean",
        "Pollenomics.ChronologyScore.TraceCommand.lower_sound",
        "chronology-trace-command-lower-axioms.txt",
    ),
    Audit(
        "Tests/Time/ChronologyTraceCommandUpperAudit.lean",
        "Pollenomics.ChronologyScore.TraceCommand.upper_sound",
        "chronology-trace-command-upper-axioms.txt",
    ),
    Audit(
        "Tests/Data/NativeRosterCurrentAudit.lean",
        "Pollenomics.NativeRosterDelta.Command.evaluate_current",
        "native-roster-delta-current-axioms.txt",
    ),
    Audit(
        "Tests/Data/NativeRosterFrozenAudit.lean",
        "Pollenomics.NativeRosterDelta.Command.evaluate_frozen",
        "native-roster-delta-frozen-axioms.txt",
    ),
    Audit(
        "Tests/Data/NativeRosterFrozenDisjointAudit.lean",
        "Pollenomics.NativeRosterDelta.accepted_frozen_disjoint",
        "native-roster-frozen-disjoint-axioms.txt",
    ),
    Audit(
        "Tests/Data/NativeRosterExclusiveDisjointAudit.lean",
        "Pollenomics.NativeRosterDelta.accepted_exclusive_disjoint",
        "native-roster-exclusive-disjoint-axioms.txt",
    ),
    Audit(
        "Tests/Data/NativeRosterDisjointAudit.lean",
        "Pollenomics.NativeRosterDelta.accepted_disjoint",
        "native-roster-delta-disjoint-axioms.txt",
    ),
    Audit(
        "Tests/Time/PersistenceSeparationAudit.lean",
        "Pollenomics.PersistenceSeparation.accepted_separation",
        "persistence-separation-axioms.txt",
    ),
    Audit(
        "Tests/Time/PersistenceSeparationCommandAudit.lean",
        "Pollenomics.PersistenceSeparation.Command.evaluate_row",
        "persistence-separation-command-axioms.txt",
    ),
    Audit(
        "Tests/Data/PollenMissingCompletionAudit.lean",
        "Pollenomics.PollenMissingCompletion.Command.evaluate_row",
        "pollen-missing-completion-axioms.txt",
    ),
    Audit(
        "Tests/Data/PollenCodetectionPartitionAudit.lean",
        "Pollenomics.PollenCodetection.pooled_partition",
        "pollen-codetection-partition-axioms.txt",
    ),
    Audit(
        "Tests/Data/PollenCodetectionDisjointAudit.lean",
        "Pollenomics.PollenCodetection.partition_disjoint",
        "pollen-codetection-disjoint-axioms.txt",
    ),
    Audit(
        "Tests/Data/PollenCodetectionImplicationAudit.lean",
        "Pollenomics.PollenCodetection.same_implies_pooled",
        "pollen-codetection-implication-axioms.txt",
    ),
    Audit(
        "Tests/Data/PollenCodetectionRosterAudit.lean",
        "Pollenomics.PollenCodetection.checked_roster",
        "pollen-codetection-roster-axioms.txt",
    ),
    Audit(
        "Tests/Data/CerealWindowSoundnessAudit.lean",
        "Pollenomics.CerealWindowWitness.accepted_observations_admitted",
        "cereal-window-soundness-axioms.txt",
    ),
    Audit(
        "Tests/Data/CerealWindowCompletenessAudit.lean",
        "Pollenomics.CerealWindowWitness.complete_on_admitted_roster",
        "cereal-window-completeness-axioms.txt",
    ),
    Audit(
        "Tests/Data/CerealWindowExistenceAudit.lean",
        "Pollenomics.CerealWindowWitness.has_pair_iff",
        "cereal-window-existence-axioms.txt",
    ),
    Audit(
        "Tests/Data/ScopedCerealWindowSoundnessAudit.lean",
        "Pollenomics.CerealWindowWitness.Scoped.accepted_observations",
        "scoped-cereal-window-soundness-axioms.txt",
    ),
    Audit(
        "Tests/Data/ScopedCerealWindowCompletenessAudit.lean",
        "Pollenomics.CerealWindowWitness.Scoped.complete_on_admitted_roster",
        "scoped-cereal-window-completeness-axioms.txt",
    ),
    Audit(
        "Tests/Data/ScopedCerealWindowAbsenceAudit.lean",
        "Pollenomics.CerealWindowWitness.Scoped.no_pair_sound",
        "scoped-cereal-window-absence-axioms.txt",
    ),
    Audit(
        "Tests/Data/PollenCategoricalCovarianceAudit.lean",
        "Pollenomics.PollenCategoricalDetection.checked_covariance",
        "pollen-categorical-covariance-axioms.txt",
    ),
    Audit(
        "Tests/Data/PollenCategoricalFormulaAudit.lean",
        "Pollenomics.PollenCategoricalDetection.checked_formula",
        "pollen-categorical-formula-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/FiniteMedianIffAudit.lean",
        "Pollenomics.FiniteMedian.finite_median_iff_minimizes",
        "finite-median-iff-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/FiniteMedianCheckAudit.lean",
        "Pollenomics.FiniteMedian.check_sound",
        "finite-median-check-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/FiniteMedianAudit.lean",
        "Pollenomics.FiniteMedian.finite_median_minimizes",
        "finite-median-loss-axioms.txt",
    ),
    Audit(
        "Tests/Data/FixedCoverIdentityAudit.lean",
        "Pollenomics.FixedCoverIdentity.check_sound",
        "fixed-cover-identity-axioms.txt",
    ),
    Audit(
        "Tests/Data/PollenFrequencyBoundsAudit.lean",
        "Pollenomics.PollenMissingCompletion.Command.evaluate_frequency",
        "pollen-frequency-bounds-axioms.txt",
    ),
    Audit(
        "Tests/Data/PollenJointWitnessAudit.lean",
        "Pollenomics.PollenCodetection.Command.evaluate_joint_witness",
        "pollen-joint-witness-axioms.txt",
    ),
    Audit(
        "Tests/Data/PollenCodetectionWitnessAudit.lean",
        "Pollenomics.PollenCodetection.Command.evaluate_witness",
        "pollen-codetection-witness-axioms.txt",
    ),
    Audit(
        "Tests/Data/PollenCodetectionCommandRosterAudit.lean",
        "Pollenomics.PollenCodetection.Command.evaluate_roster",
        "pollen-codetection-command-roster-axioms.txt",
    ),
    Audit(
        "Tests/Data/PollenCodetectionCommandRowAudit.lean",
        "Pollenomics.PollenCodetection.Command.evaluate_row",
        "pollen-codetection-command-row-axioms.txt",
    ),
    Audit(
        "Tests/Time/ChronologyScoreCertificateAudit.lean",
        "Pollenomics.ChronologyScore.certificateCheck_sound",
        "chronology-score-certificate-axioms.txt",
    ),
    Audit(
        "Tests/Time/ChronologyScoreCommandAudit.lean",
        "Pollenomics.ChronologyScore.Command.evaluate_sound",
        "chronology-score-command-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestPlanSoundAudit.lean",
        "Pollenomics.Deepest.planCheck_sound",
        "deepest-plan-sound-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestPlanUniqueAudit.lean",
        "Pollenomics.Deepest.planCheck_unique",
        "deepest-plan-unique-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestSelectedUniqueAudit.lean",
        "Pollenomics.Deepest.selected_unique_iff_every",
        "deepest-selected-unique-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestPendingSelectedAudit.lean",
        "Pollenomics.Deepest.pending_zero_iff_selected",
        "deepest-pending-selected-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestSelectedReportedAudit.lean",
        "Pollenomics.Deepest.resolveSelected_reported",
        "deepest-selected-reported-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestPendingCountAudit.lean",
        "Pollenomics.Deepest.pendingCount_exact",
        "deepest-pending-count-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestSelectedCountAudit.lean",
        "Pollenomics.Deepest.selected_unique_iff",
        "deepest-selected-count-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestPlanCommandAudit.lean",
        "Pollenomics.Deepest.PlanCommand.validPlan_sound",
        "deepest-plan-command-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestPlanCommandUniqueAudit.lean",
        "Pollenomics.Deepest.PlanCommand.validPlan_unique",
        "deepest-plan-command-unique-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestPlanBatchSoundAudit.lean",
        "Pollenomics.Deepest.PlanCommand.validPlans_sound",
        "deepest-plan-batch-sound-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestPlanBatchUniqueAudit.lean",
        "Pollenomics.Deepest.PlanCommand.validPlans_unique",
        "deepest-plan-batch-unique-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestIndicesAudit.lean",
        "Pollenomics.Deepest.indicesCheck_sound",
        "deepest-indices-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestIndicesResolutionAudit.lean",
        "Pollenomics.Deepest.indicesCheck_resolution",
        "deepest-indices-resolution-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestPositiveResolutionAudit.lean",
        "Pollenomics.Deepest.resolve_positive_leads",
        "deepest-positive-resolution-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestIrrelevantResolutionAudit.lean",
        "Pollenomics.Deepest.resolve_irrelevant_preserves",
        "deepest-irrelevant-resolution-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestRelevantUniqueAudit.lean",
        "Pollenomics.Deepest.resolve_relevant_unique",
        "deepest-relevant-unique-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestUnknownCountAudit.lean",
        "Pollenomics.Deepest.count_earlier_unknowns",
        "deepest-unknown-count-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestReportedPreservedAudit.lean",
        "Pollenomics.Deepest.resolve_preserves_reported",
        "deepest-reported-preserved-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestRelevantDecreasesAudit.lean",
        "Pollenomics.Deepest.resolve_relevant_decreases",
        "deepest-relevant-decreases-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestResolutionUniqueAudit.lean",
        "Pollenomics.Deepest.unique_reported_iff",
        "deepest-resolution-unique-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestResolutionCheckAudit.lean",
        "Pollenomics.Deepest.resolutionCheck_sound",
        "deepest-resolution-check-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestResolutionDecisionAudit.lean",
        "Pollenomics.Deepest.resolutionCheck_unique",
        "deepest-resolution-decision-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestWitnessAudit.lean",
        "Pollenomics.Deepest.witnessCheck_sound",
        "deepest-witness-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestWitnessBatchAudit.lean",
        "Pollenomics.Deepest.witnessBatchCheck_sound",
        "deepest-witness-batch-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestDetectionBatchWitnessAudit.lean",
        "Pollenomics.Deepest.DetectionCommand.completeBatch_witness",
        "deepest-detection-batch-witness-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestDetectionBatchResolutionAudit.lean",
        "Pollenomics.Deepest.DetectionCommand.completeBatch_resolution",
        "deepest-detection-batch-resolution-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestDetectionBatchIndicesAudit.lean",
        "Pollenomics.Deepest.DetectionCommand.completeBatch_indices",
        "deepest-detection-batch-indices-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestCardinalityAttainableAudit.lean",
        "Pollenomics.Deepest.checked_candidate_attainable",
        "deepest-cardinality-attainable-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestCardinalityCompleteAudit.lean",
        "Pollenomics.Deepest.checked_completion_reported",
        "deepest-cardinality-complete-axioms.txt",
    ),
    Audit(
        "Tests/Time/DepthSourceRosterAudit.lean",
        "Pollenomics.DepthSourceRoster.raw_intercept",
        "depth-source-roster-axioms.txt",
    ),
    Audit(
        "Tests/Time/CommonInterceptAudit.lean",
        "Pollenomics.CommonIntercept.pairwise_common_intercept",
        "common-intercept-axioms.txt",
    ),
    Audit(
        "Tests/Time/RationalDepthBridgeAudit.lean",
        "Pollenomics.RationalBounds.sourceCheck_sound",
        "rational-depth-bridge-axioms.txt",
    ),
    Audit(
        "Tests/Time/RationalBoundsExistenceAudit.lean",
        "Pollenomics.RationalBounds.exists_rational",
        "rational-bounds-existence-axioms.txt",
    ),
    Audit(
        "Tests/Time/RationalBoundsCertificateAudit.lean",
        "Pollenomics.RationalBounds.check_sound",
        "rational-bounds-certificate-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestDetectionIndexAudit.lean",
        "Pollenomics.Deepest.possible_index_lt",
        "deepest-detection-index-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestDetectionAudit.lean",
        "Pollenomics.Deepest.exact_possibilities",
        "deepest-detection-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/DeepestDetectionCheckAudit.lean",
        "Pollenomics.Deepest.check_sound",
        "deepest-detection-check-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/SpatialRefinementNestingAudit.lean",
        "Pollenomics.SpatialRefinement.check_nests",
        "spatial-refinement-nesting-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/SpatialRefinementAudit.lean",
        "Pollenomics.SpatialRefinement.check_sound",
        "spatial-refinement-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/SpatialRefinementLowerAudit.lean",
        "Pollenomics.SpatialRefinement.list_lower_nests",
        "spatial-refinement-lower-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/SpatialRefinementUpperAudit.lean",
        "Pollenomics.SpatialRefinement.list_upper_nests",
        "spatial-refinement-upper-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/JointCoverPureAudit.lean",
        "Pollenomics.JointCover.checkPure_minimum",
        "joint-cover-pure-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/JointCoverWeightedAudit.lean",
        "Pollenomics.JointCover.weighted_lower",
        "joint-cover-weighted-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/JointCoverMinimaxAudit.lean",
        "Pollenomics.JointCover.minimax_lower",
        "joint-cover-minimax-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/JointCoverOptimalAudit.lean",
        "Pollenomics.JointCover.check_optimal",
        "joint-cover-optimal-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadFromConversionAudit.lean",
        "Pollenomics.SeadFromSupport.ad_from_iff_bp_at_most",
        "sead-from-conversion-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadFromIntersectionAudit.lean",
        "Pollenomics.SeadFromSupport.phase_intersection",
        "sead-from-intersection-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadFromEmptyAudit.lean",
        "Pollenomics.SeadFromSupport.phase_empty_iff",
        "sead-from-empty-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadFromSingletonAudit.lean",
        "Pollenomics.SeadFromSupport.phase_singleton_iff",
        "sead-from-singleton-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadFromCheckerAudit.lean",
        "Pollenomics.SeadFromSupport.valid_sound",
        "sead-from-checker-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/CompositionMomentEnvelopeMassAudit.lean",
        "Pollenomics.CompositionMomentEnvelopes.momentMass_fixed_total",
        "composition-envelope-mass-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/CompositionMomentEnvelopeBudgetAudit.lean",
        "Pollenomics.CompositionMomentEnvelopes.horn_error_budget",
        "composition-envelope-budget-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/CompositionMomentEnvelopeClosureAudit.lean",
        "Pollenomics.CompositionMomentEnvelopes.closed_horn_error_radius",
        "composition-envelope-closure-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/CompositionMomentEnvelopeBoundaryAudit.lean",
        "Pollenomics.CompositionMomentEnvelopes.closed_boundary_witness",
        "composition-envelope-boundary-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularCapacityAsymmetricMaximumAudit.lean",
        "Pollenomics.AngularCapacityAsymmetric.checked_maximum_asymmetric",
        "angular-capacity-asymmetric-maximum-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularCapacityAsymmetricMinimumAudit.lean",
        "Pollenomics.AngularCapacityAsymmetric.checked_minimum_asymmetric",
        "angular-capacity-asymmetric-minimum-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularCapacityOptimalMaximumAudit.lean",
        "Pollenomics.AngularCapacityOptimal.checked_maximum_stability",
        "angular-capacity-optimal-maximum-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularCapacityOptimalMinimumAudit.lean",
        "Pollenomics.AngularCapacityOptimal.checked_minimum_stability",
        "angular-capacity-optimal-minimum-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularCapacityScoreAudit.lean",
        "Pollenomics.AngularCapacityScore.capacity_repair_score_bound",
        "angular-capacity-score-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularCapacityRepairFeasibleAudit.lean",
        "Pollenomics.AngularCapacityRepair.repair_exists",
        "angular-capacity-repair-feasible-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularCapacityRepairBoundedAudit.lean",
        "Pollenomics.AngularCapacityRepair.bounded_repair",
        "angular-capacity-repair-bounded-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularGroupedMaximumCoverageAudit.lean",
        "Pollenomics.AngularGroupedCoverage.maximum_child_coverage",
        "angular-grouped-maximum-coverage-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularGroupedMinimumCoverageAudit.lean",
        "Pollenomics.AngularGroupedCoverage.minimum_child_coverage",
        "angular-grouped-minimum-coverage-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularGroupedMaximumSegmentAudit.lean",
        "Pollenomics.AngularGroupedSegment.maximum_child_segment",
        "angular-grouped-maximum-segment-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularGroupedMinimumSegmentAudit.lean",
        "Pollenomics.AngularGroupedSegment.minimum_child_segment",
        "angular-grouped-minimum-segment-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularGroupedMaximumBoundAudit.lean",
        "Pollenomics.AngularGroupedOptimum.checked_maximum_child_plan",
        "angular-grouped-maximum-bound-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularGroupedMinimumBoundAudit.lean",
        "Pollenomics.AngularGroupedOptimum.checked_minimum_child_plan",
        "angular-grouped-minimum-bound-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularGroupedMaximumWitnessAudit.lean",
        "Pollenomics.AngularGroupedOptimum.checked_maximum_child_witness",
        "angular-grouped-maximum-witness-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularGroupedMinimumWitnessAudit.lean",
        "Pollenomics.AngularGroupedOptimum.checked_minimum_child_witness",
        "angular-grouped-minimum-witness-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularMaximumCutoffCoverageAudit.lean",
        "Pollenomics.AngularCutoffCoverage.checked_maximum_cutoff_coverage",
        "angular-maximum-cutoff-coverage-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularMinimumCutoffCoverageAudit.lean",
        "Pollenomics.AngularCutoffCoverage.checked_minimum_cutoff_coverage",
        "angular-minimum-cutoff-coverage-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularMassMinimumSegmentWitnessAudit.lean",
        "Pollenomics.AngularMassMinimumSegment.checked_minimum_segment_witness",
        "angular-mass-minimum-segment-witness-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularMassMinimumSegmentFormulaAudit.lean",
        "Pollenomics.AngularMassMinimumSegment.checked_minimum_segment_formula",
        "angular-mass-minimum-segment-formula-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularMassSegmentWitnessAudit.lean",
        "Pollenomics.AngularMassSegment.checked_segment_witness",
        "angular-mass-segment-witness-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularMassSegmentFormulaAudit.lean",
        "Pollenomics.AngularMassSegment.checked_segment_formula",
        "angular-mass-segment-formula-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularMassAffineScoreAudit.lean",
        "Pollenomics.AngularMassAffine.checked_score_affine",
        "angular-mass-affine-score-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularMassAffineMaximumAudit.lean",
        "Pollenomics.AngularMassAffine.checked_shared_cutoff_affine",
        "angular-mass-affine-maximum-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularMassAffineMinimumAudit.lean",
        "Pollenomics.AngularMassAffine.checked_minimum_shared_cutoff_affine",
        "angular-mass-affine-minimum-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularMassConcavityMaximumAudit.lean",
        "Pollenomics.AngularMassConcavity.checked_maximum_concavity",
        "angular-mass-concavity-maximum-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularMassConcavityMinimumAudit.lean",
        "Pollenomics.AngularMassConcavity.checked_minimum_convexity",
        "angular-mass-concavity-minimum-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularMassEnvelopeMaximumAudit.lean",
        "Pollenomics.AngularMassEnvelope.normalized_max_nonincreasing",
        "angular-mass-envelope-maximum-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularMassEnvelopeMinimumAudit.lean",
        "Pollenomics.AngularMassEnvelope.normalized_min_nondecreasing",
        "angular-mass-envelope-minimum-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularSectorRangeAudit.lean",
        "Pollenomics.AngularSectorRange.attainable_iff_range",
        "angular-sector-range-range-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularSectorRangeEndpointAudit.lean",
        "Pollenomics.AngularSectorRange.endpoint_attainment",
        "angular-sector-range-endpoint-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularSectorRangeScoreAudit.lean",
        "Pollenomics.AngularSectorRange.range_witness_preserves_score",
        "angular-sector-range-score-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularSectorRangeCapacityAudit.lean",
        "Pollenomics.AngularSectorRange.over_capacity_refused",
        "angular-sector-range-capacity-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularOptimalFaceAudit.lean",
        "Pollenomics.AngularOptimalFace.checked_optimal_face",
        "angular-optimal-face-face-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularOptimalFaceUniqueAudit.lean",
        "Pollenomics.AngularOptimalFace.zero_cutoff_capacity_unique",
        "angular-optimal-face-unique-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularOptimalFaceTieAudit.lean",
        "Pollenomics.AngularOptimalFace.tied_allocation_witness",
        "angular-optimal-face-tie-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularJointPrimalAudit.lean",
        "Pollenomics.AngularJoint.primal_check_sound",
        "angular-joint-primal-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularJointSeparationAudit.lean",
        "Pollenomics.AngularJoint.separation_excludes",
        "angular-joint-separation-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularJointExclusiveAudit.lean",
        "Pollenomics.AngularJoint.primal_dual_exclusive",
        "angular-joint-exclusive-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularJointExclusionAudit.lean",
        "Pollenomics.AngularJoint.marginal_box_excludes_all",
        "angular-joint-exclusion-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularJointWitnessAudit.lean",
        "Pollenomics.AngularJoint.feasible_allocation_accepted",
        "angular-joint-witness-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularRatioUpperAudit.lean",
        "Pollenomics.AngularRatio.certified_ratio_upper",
        "angular-ratio-upper-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularRatioLowerAudit.lean",
        "Pollenomics.AngularRatio.certified_ratio_lower",
        "angular-ratio-lower-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularRatioWitnessAudit.lean",
        "Pollenomics.AngularRatio.three_sector_ratio_witness",
        "angular-ratio-witness-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularRobustnessRegretAudit.lean",
        "Pollenomics.AngularRobustness.certified_regret",
        "angular-robustness-regret-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularRobustnessMinimumAudit.lean",
        "Pollenomics.AngularRobustness.certified_minimum_regret",
        "angular-robustness-minimum-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularRobustnessValueAudit.lean",
        "Pollenomics.AngularRobustness.certified_value_envelope",
        "angular-robustness-value-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularRobustnessOrderingAudit.lean",
        "Pollenomics.AngularRobustness.strict_cutoff_order",
        "angular-robustness-ordering-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularRobustnessPerturbationAudit.lean",
        "Pollenomics.AngularRobustness.perturbation_bound",
        "angular-robustness-perturbation-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularIntervalOuterAudit.lean",
        "Pollenomics.AngularInterval.coarse_outer_bound",
        "angular-interval-outer-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularIntervalProportionalAudit.lean",
        "Pollenomics.AngularInterval.proportional_coarsening",
        "angular-interval-proportional-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularIntervalLowerEndpointAudit.lean",
        "Pollenomics.AngularInterval.lower_endpoint_exact_iff",
        "angular-interval-lower-endpoint-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularIntervalUpperEndpointAudit.lean",
        "Pollenomics.AngularInterval.upper_endpoint_exact_iff",
        "angular-interval-upper-endpoint-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularIntervalBridgeAudit.lean",
        "Pollenomics.AngularInterval.angular_mass_and_score",
        "angular-interval-bridge-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularPartitionExpansionAudit.lean",
        "Pollenomics.AngularPartition.expansion_witness",
        "angular-partition-expansion-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularPartitionAggregationAudit.lean",
        "Pollenomics.AngularPartition.aggregate_plan",
        "angular-partition-aggregation-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularPartitionChildBridgeAudit.lean",
        "Pollenomics.AngularPartition.child_angular_equivalence",
        "angular-partition-child-bridge-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AngularPartitionParentBridgeAudit.lean",
        "Pollenomics.AngularPartition.parent_angular_equivalence",
        "angular-partition-parent-bridge-axioms.txt",
    ),
    Audit(
        "Tests/Data/ConditionalUnionFiniteAudit.lean",
        "conditionalUnionFiniteCheck_sound",
        "conditional-union-finite-owner-axioms.txt",
    ),
    Audit(
        "Tests/Data/ConditionalUnionAttainmentAudit.lean",
        "Pollenomics.ConditionalUnionSharp.checked_row_attains",
        "conditional-union-attainment-axioms.txt",
    ),
    Audit(
        "Tests/Data/ConditionalUnionOwnerAudit.lean",
        "Pollenomics.ConditionalUnionSharp.owner_lower_preserves_information",
        "conditional-union-owner-axioms.txt",
    ),
    Audit(
        "Tests/Data/ConditionalUnionIntersectionAudit.lean",
        "Pollenomics.ConditionalUnionSharp.intersection_witness",
        "conditional-union-intersection-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/PairwiseCovarianceBoundAudit.lean",
        "Pollenomics.PairwiseCovariance.covariance_envelope",
        "pairwise-covariance-bound-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/PairwiseCovarianceZeroAudit.lean",
        "Pollenomics.PairwiseCovariance.zero_mean_joint",
        "pairwise-covariance-zero-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/PairwiseCovarianceEndpointAudit.lean",
        "Pollenomics.PairwiseCovariance.endpoints_attain",
        "pairwise-covariance-endpoint-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/PairwiseCovarianceAdmissionAudit.lean",
        "Pollenomics.PairwiseCovariance.lower_admissible",
        "pairwise-covariance-admission-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/PairwiseCovarianceUpperAdmissionAudit.lean",
        "Pollenomics.PairwiseCovariance.upper_admissible",
        "pairwise-covariance-upper-admission-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/BoundedPopulationExclusionAudit.lean",
        "Pollenomics.BoundedPopulationVariance.violation_excludes_law",
        "bounded-population-exclusion-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/BoundedPopulationLawAudit.lean",
        "Pollenomics.BoundedPopulationVariance.population_bound",
        "bounded-population-law-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/BoundedPopulationCheckAudit.lean",
        "Pollenomics.BoundedPopulationVariance.check_sound",
        "bounded-population-check-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/FiniteDrawVarianceBoundAudit.lean",
        "Pollenomics.FiniteDrawVariance.centered_variance_bound",
        "finite-draw-variance-bound-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/FiniteDrawVarianceWitnessAudit.lean",
        "Pollenomics.FiniteDrawVariance.extremal_centered_attains",
        "finite-draw-variance-witness-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/CompositionMomentsWitnessAudit.lean",
        "Pollenomics.CompositionMoments.five_taxon_no_finite_witness",
        "composition-moments-witness-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/CompositionMomentsCovarianceAudit.lean",
        "Pollenomics.CompositionMoments.covariance_matrix_nonnegative",
        "composition-moments-covariance-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadJointCreditConservationAudit.lean",
        "Pollenomics.SeadJointCreditConservation.impossibleCheck_sound",
        "sead-joint-credit-conservation-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadJointCreditAudit.lean",
        "Pollenomics.SeadJointCredit.jointCheck_sound",
        "sead-joint-credit-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadJointCreditRowAudit.lean",
        "Pollenomics.SeadJointCredit.rowValid_sound",
        "sead-joint-credit-row-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadCoverageBoundsAudit.lean",
        "Pollenomics.SeadCoverageBounds.sourceBoundsCheck_sound",
        "sead-coverage-bounds-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadCoverageCoextensiveAudit.lean",
        "Pollenomics.SeadCoverageCredit.sourceCreditCheck_coextensive",
        "sead-coverage-coextensive-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadCoverageCreditAudit.lean",
        "Pollenomics.SeadCoverageCredit.sourceCreditCheck_sound",
        "sead-coverage-credit-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadCoverageCreditUniqueAudit.lean",
        "Pollenomics.SeadCoverageCredit.sourceCreditCheck_unique",
        "sead-coverage-credit-unique-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadPhaseUniquenessAudit.lean",
        "Pollenomics.SeadPhaseUniqueness.uniqueCheck_sound",
        "sead-phase-uniqueness-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadCommonRosterAudit.lean",
        "Pollenomics.SeadCommonSupport.common_support",
        "sead-common-roster-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadCommonSupportAudit.lean",
        "Pollenomics.SeadCommonSupport.intersectionCheck_sound",
        "sead-common-support-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadIntervalsAudit.lean",
        "Pollenomics.SeadIntervals.phasesCheck_sound",
        "sead-intervals-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadWindowAudit.lean",
        "Pollenomics.SeadWindow.check_sound",
        "sead-window-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadSingleSplitAudit.lean",
        "Pollenomics.SeadSingleSplit.singleRosterCheck_sole",
        "sead-single-split-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadSingleSplitRosterAudit.lean",
        "Pollenomics.SeadSingleSplit.singleRosterCheck_sound",
        "sead-single-split-roster-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadPhaseSplitAudit.lean",
        "Pollenomics.SeadPhaseSplit.sourceSplitCheck_sound",
        "sead-phase-split-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadPhaseNoSplitAudit.lean",
        "Pollenomics.SeadPhaseSplit.sourceNoSplitCheck_sound",
        "sead-phase-no-split-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadClaimWithdrawalAudit.lean",
        "Pollenomics.SeadClaimWithdrawal.resilienceCheck_sound",
        "sead-claim-withdrawal-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadClaimWithdrawalWitnessAudit.lean",
        "Pollenomics.SeadClaimWithdrawal.resilienceCheck_vulnerable_witness",
        "sead-claim-withdrawal-witness-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadClaimCoverAudit.lean",
        "Pollenomics.SeadClaimCover.coverCheck_sound",
        "sead-claim-cover-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadGapCardinalityAudit.lean",
        "Pollenomics.SeadGapCardinality.countsCheck_sound",
        "sead-gap-cardinality-axioms.txt",
    ),
    Audit(
        "Tests/Data/SwedishVegetationAudit.lean",
        "Pollenomics.SwedishVegetation.sound",
        "swedish-vegetation-axioms.txt",
    ),
    Audit(
        "Tests/Data/SwedishVegetationRoundingAudit.lean",
        "Pollenomics.SwedishVegetation.preserveOrder",
        "swedish-vegetation-rounding-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/TwoTaxonRatioCheckedUpAudit.lean",
        "Pollenomics.TwoTaxonResponseRatio.checked_up",
        "two-taxon-ratio-checked-up-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/TwoTaxonRatioCheckedDownAudit.lean",
        "Pollenomics.TwoTaxonResponseRatio.checked_down",
        "two-taxon-ratio-checked-down-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/TwoTaxonRatioCheckedCrossingAudit.lean",
        "Pollenomics.TwoTaxonResponseRatio.checked_crossing",
        "two-taxon-ratio-checked-crossing-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/TwoTaxonRatioCheckAudit.lean",
        "Pollenomics.TwoTaxonResponseRatio.check_sound",
        "two-taxon-ratio-check-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/TwoTaxonRatioBoxAudit.lean",
        "Pollenomics.TwoTaxonResponseRatio.robust_direction",
        "two-taxon-ratio-box-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/TwoTaxonRatioReversalAudit.lean",
        "Pollenomics.TwoTaxonResponseRatio.reversible_endpoints",
        "two-taxon-ratio-reversal-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/TwoTaxonRatioShareAudit.lean",
        "Pollenomics.TwoTaxonResponseRatio.share_direction",
        "two-taxon-ratio-share-axioms.txt",
    ),
    Audit(
        "Tests/Data/KrageholmPanelAudit.lean",
        "Pollenomics.KrageholmPanel.sound",
        "krageholm-panel-axioms.txt",
    ),
    Audit(
        "Tests/Data/HydeScenarioBoundAudit.lean",
        "Pollenomics.HydeScenarioSupport.numeric_bound",
        "hyde-scenario-bound-axioms.txt",
    ),
    Audit(
        "Tests/Data/HydeScenarioOrderedAudit.lean",
        "Pollenomics.HydeScenarioSupport.ordered_numeric_bound",
        "hyde-scenario-ordered-axioms.txt",
    ),
    Audit(
        "Tests/Data/HydeScenarioSharpAudit.lean",
        "Pollenomics.HydeScenarioSupport.sharp",
        "hyde-scenario-sharp-axioms.txt",
    ),
    Audit(
        "Tests/Data/HydeScenarioCheckAudit.lean",
        "Pollenomics.HydeScenarioSupport.check_sound",
        "hyde-scenario-check-axioms.txt",
    ),
    Audit(
        "Tests/Data/HydeSharedFrontierAudit.lean",
        "Pollenomics.HydeSharedFrontier.checked_frontier_exact",
        "hyde-shared-frontier-axioms.txt",
    ),
    Audit(
        "Tests/Data/HydeSharedFrontierWitnessAudit.lean",
        "Pollenomics.HydeSharedFrontier.checked_witness",
        "hyde-shared-frontier-witness-axioms.txt",
    ),
    Audit(
        "Tests/Data/HydeTrajectoryAudit.lean",
        "Pollenomics.HydeTrajectories.solve_correct",
        "hyde-trajectory-axioms.txt",
    ),
    Audit(
        "Tests/Data/RootsiLandClimForcingAudit.lean",
        "Pollenomics.RootsiLandClimSupport.forced_iff",
        "rootsi-landclim-forcing-axioms.txt",
    ),
    Audit(
        "Tests/Data/RootsiLandClimSupportAudit.lean",
        "Pollenomics.RootsiLandClimSupport.check_sound",
        "rootsi-landclim-support-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/SupportSignReversalAudit.lean",
        "Pollenomics.SupportSignReversal.check_sound",
        "support-sign-reversal-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/SupportSignEnclosureAudit.lean",
        "Pollenomics.SupportSignReversal.check_enclosures_sound",
        "support-sign-enclosure-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/HellingerPanelShareAudit.lean",
        "Pollenomics.HellingerPanel.checkShare_sound",
        "hellinger-panel-share-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/GroupedConditioningAudit.lean",
        "Pollenomics.LoveGroupedConditioning.check_sound",
        "love-grouped-conditioning-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/GroupedAgreementAudit.lean",
        "Pollenomics.LoveGroupedConditioning.checked_sign_homogeneous_agreement",
        "love-grouped-agreement-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/ForwardShellAdditivityAudit.lean",
        "Pollenomics.additive_shell_normalized",
        "love-forward-shell-additivity-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/AcceptedEventClockAudit.lean",
        "Pollenomics.AcceptedEventClock.check_stationarity",
        "accepted-event-clock-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/SharedLakeGapAudit.lean",
        "Pollenomics.SharedLakeGap.check_minimum",
        "shared-lake-gap-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/WindowReassignmentAudit.lean",
        "Pollenomics.WindowReassignment.partition_lower_bound",
        "window-reassignment-axioms.txt",
    ),
    Audit(
        "Tests/Data/NativeMeasureDispositionAudit.lean",
        "Pollenomics.NativeMeasureDisposition.check_sound",
        "native-measure-disposition-axioms.txt",
    ),
    Audit(
        "Tests/Data/AadrEvidencePermutationAudit.lean",
        "Pollenomics.AadrEvidence.conflicts_permutation",
        "aadr-evidence-permutation-axioms.txt",
    ),
    Audit(
        "Tests/Data/AadrEvidenceMissingComplementAudit.lean",
        "Pollenomics.AadrEvidence.missing_complement",
        "aadr-evidence-missing-complement-axioms.txt",
    ),
    Audit(
        "Tests/Data/AadrEvidenceEquivalentClaimsAudit.lean",
        "Pollenomics.AadrEvidence.same_decoded_claims",
        "aadr-evidence-equivalent-claims-axioms.txt",
    ),
    Audit(
        "Tests/Data/AadrEvidenceCheckerAudit.lean",
        "Pollenomics.AadrEvidence.check_sound",
        "aadr-evidence-checker-axioms.txt",
    ),
    Audit(
        "Tests/Data/DispositionMassAudit.lean",
        "Pollenomics.Disposition.mass_conservation",
        "disposition-mass-axioms.txt",
    ),
    Audit(
        "Tests/Data/DispositionPriorityAudit.lean",
        "Pollenomics.Disposition.priorityCheck_sound",
        "disposition-priority-axioms.txt",
    ),
    Audit(
        "Tests/Data/DispositionSwappedMassAudit.lean",
        "Pollenomics.Disposition.swapped_mass_conservation",
        "disposition-swapped-mass-axioms.txt",
    ),
    Audit(
        "Tests/Data/DispositionSwappedRetentionAudit.lean",
        "Pollenomics.Disposition.swapped_retention",
        "disposition-swapped-retention-axioms.txt",
    ),
    Audit(
        "Tests/Data/DispositionCheckAudit.lean",
        "Pollenomics.Disposition.check_sound",
        "disposition-check-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/PanelCompletionAudit.lean",
        "Pollenomics.selectedShare_decreases_with_omitted_weight",
        "panel-completion-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/SharedPPEDirectionAudit.lean",
        "Pollenomics.sharedPPEDirection",
        "shared-ppe-direction-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/TwoTaxonRelabelCheckAudit.lean",
        "Pollenomics.TwoTaxonRelabel.minimumCheck_sound",
        "two-taxon-relabel-check-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/TwoTaxonRelabelSequenceAudit.lean",
        "Pollenomics.TwoTaxonRelabel.no_shorter_sequence",
        "two-taxon-relabel-sequence-axioms.txt",
    ),
    Audit(
        "Tests/Data/PairingAudit.lean",
        "Pollenomics.pairingCheck_sound",
        "pairing-axioms.txt",
    ),
    Audit(
        "Tests/Data/CountAudit.lean", "Pollenomics.countCheck_sound", "count-axioms.txt"
    ),
    Audit(
        "Tests/Methods/REVEALS/NormalizationAudit.lean",
        "Pollenomics.normalizationCheck_sound",
        "normalization-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/NormalizationSwapAudit.lean",
        "Pollenomics.normalizationCheck_swapped",
        "normalization-swap-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/LoveEquationAudit.lean",
        "Pollenomics.loveEquationCheck_sound",
        "love-equation-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/LoveRegionalCorrectionAudit.lean",
        "Pollenomics.regionalCorrectionCheck_sound",
        "love-regional-correction-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/RegionalCorrectionFactorsAudit.lean",
        "Pollenomics.regionalCorrectionFactors_sound",
        "love-regional-correction-factors-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/RegionalCorrectionSignedClosureAudit.lean",
        "Pollenomics.regionalCorrection_signedClosure",
        "love-regional-correction-signed-closure-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/RegionalCorrectionSignedPanelAudit.lean",
        "Pollenomics.regionalCorrectionSignedPanel_closes",
        "love-regional-correction-signed-panel-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/LoveForwardMassAudit.lean",
        "Pollenomics.forwardMassCheck_closure",
        "love-forward-mass-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/LoveRingGateAudit.lean",
        "Pollenomics.loveRingGateCheck_sound",
        "love-ring-gate-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/LoveCovarianceAudit.lean",
        "Pollenomics.covarianceCheck_sound",
        "love-covariance-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/LoveConditioningAudit.lean",
        "Pollenomics.conditionedCheck_sound",
        "love-conditioning-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/LoveDrawAccountingAudit.lean",
        "Pollenomics.loveDrawAccountingCheck_sound",
        "love-draw-accounting-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/LoveClampSupportAudit.lean",
        "Pollenomics.clampCover_support",
        "love-clamp-support-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/LoveClampIdempotenceAudit.lean",
        "Pollenomics.clampCover_idempotent",
        "love-clamp-idempotence-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/LoveConditioningIdempotenceAudit.lean",
        "Pollenomics.conditionedCheck_idempotent",
        "love-conditioning-idempotence-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/StandardErrorDispositionAudit.lean",
        "Pollenomics.triangleEnvelopeCheck_disposition",
        "se-triangle-disposition-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/WeightedCancellationAudit.lean",
        "Pollenomics.normalized_and_signed",
        "weighted-cancellation-attribution-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/WeightedCancellationResidualAudit.lean",
        "Pollenomics.normalized_source_residual",
        "weighted-cancellation-source-residual-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/DirectionalCancellationAudit.lean",
        "Pollenomics.directionalCancellationCheck_sound",
        "directional-cancellation-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/StandardErrorSoundAudit.lean",
        "Pollenomics.triangleEnvelopeCheck_sound",
        "se-triangle-sound-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/StandardErrorTriangleAudit.lean",
        "Pollenomics.triangle_envelope_iff",
        "se-triangle-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/FiniteDiagonalAudit.lean",
        "Pollenomics.finiteDiagonalCheck_sound",
        "love-finite-diagonal-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/FiniteCovarianceAudit.lean",
        "Pollenomics.FiniteCovariance.finiteCovarianceCheck_sound",
        "love-finite-covariance-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/PairedRadiusContrastAudit.lean",
        "Pollenomics.PairedRadius.contrast_identity",
        "love-paired-radius-contrast-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/PairedRadiusSelectionAudit.lean",
        "Pollenomics.PairedRadius.selection_identity",
        "love-paired-radius-selection-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/FiniteCovarianceGramAudit.lean",
        "Pollenomics.FiniteCovariance.finiteCovariance_psd",
        "love-finite-covariance-gram-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/FiniteCovarianceCenteringAudit.lean",
        "Pollenomics.FiniteCovariance.centered_draw_total",
        "love-finite-covariance-centering-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/FiniteCovarianceClosureAudit.lean",
        "Pollenomics.FiniteCovariance.finiteCovariance_rows_zero",
        "love-finite-covariance-closure-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/FiniteCovarianceWeightsAudit.lean",
        "Pollenomics.FiniteCovarianceWeights.checked_scaled_quadratic",
        "love-finite-covariance-weights-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/FiniteCovarianceWeightedCheckAudit.lean",
        "Pollenomics.FiniteCovarianceWeights.weightedCovarianceCheck_sound",
        "love-finite-covariance-weighted-check-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/FiniteCovarianceWeightAlignmentAudit.lean",
        "Pollenomics.FiniteCovarianceWeights.align_correct",
        "love-finite-covariance-weight-alignment-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/FiniteCovarianceResidualAudit.lean",
        "Pollenomics.FiniteCovariance.finiteCovariance_row_residual",
        "love-finite-covariance-residual-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/CovarianceCrossProductAudit.lean",
        "Pollenomics.FiniteCovariance.centered_gram_cross",
        "love-covariance-cross-product-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/CovarianceScalingAudit.lean",
        "Pollenomics.FiniteCovariance.cross_numerator_scale",
        "love-covariance-scaling-axioms.txt",
    ),
    Audit(
        "Tests/Data/ConditionalUnionAudit.lean",
        "Pollenomics.conditionalUnion_bounds",
        "conditional-union-axioms.txt",
    ),
    Audit(
        "Tests/Data/OmittedCategoryAudit.lean",
        "Pollenomics.omittedCategory_unbounded",
        "omitted-category-axioms.txt",
    ),
    Audit(
        "Tests/Data/DisjointOwnerSumAudit.lean",
        "Pollenomics.disjointOwner_lower_sum",
        "disjoint-owner-sum-axioms.txt",
    ),
    Audit(
        "Tests/Data/ConditionalUnionCheckAudit.lean",
        "Pollenomics.conditionalUnionCheck_sound",
        "conditional-union-check-axioms.txt",
    ),
    Audit(
        "Tests/Time/MarginalWindowAudit.lean",
        "Pollenomics.marginalWindowCheck_sound",
        "marginal-window-axioms.txt",
    ),
    Audit(
        "Tests/Time/MarginalWindowVerdictAudit.lean",
        "Pollenomics.MarginalWindowCommand.verdict_exact",
        "marginal-window-verdict-axioms.txt",
    ),
    Audit(
        "Tests/Time/CanonicalIntegerRoundTripAudit.lean",
        "Pollenomics.CanonicalInteger.decode_encode",
        "canonical-integer-round-trip-axioms.txt",
    ),
    Audit(
        "Tests/Time/CanonicalPointBatchAudit.lean",
        "Pollenomics.PointWindowCommand.canonicalBatchCheck_sound",
        "canonical-point-batch-axioms.txt",
    ),
    Audit(
        "Tests/Time/PointWindowBatchAudit.lean",
        "Pollenomics.PointWindowCommand.batch_sound",
        "point-window-batch-axioms.txt",
    ),
    Audit(
        "Tests/Time/AgeSelectedDecisionAudit.lean",
        "Pollenomics.AgeDecision.selected_sound",
        "age-selected-decision-axioms.txt",
    ),
    Audit(
        "Tests/Time/AgeExcludedDecisionAudit.lean",
        "Pollenomics.AgeDecision.excluded_sound",
        "age-excluded-decision-axioms.txt",
    ),
    Audit(
        "Tests/Time/AgeRejectedDecisionAudit.lean",
        "Pollenomics.AgeDecision.rejected_iff",
        "age-rejected-decision-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/IncreasingDecisionAudit.lean",
        "Pollenomics.FiniteDirection.evaluateIncreasing_sound",
        "reveals-increasing-decision-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/DecreasingDecisionAudit.lean",
        "Pollenomics.FiniteDirection.evaluateDecreasing_sound",
        "reveals-decreasing-decision-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/EqualDecisionAudit.lean",
        "Pollenomics.FiniteDirection.evaluateEqual_sound",
        "reveals-equal-decision-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/MixedDecisionAudit.lean",
        "Pollenomics.FiniteDirection.evaluateMixed_sound",
        "reveals-mixed-decision-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadCapturePostureAudit.lean",
        "Pollenomics.SeadCapturePosture.captured_of_positive_family",
        "sead-capture-posture-axioms.txt",
    ),
    Audit(
        "Tests/Time/PlaybackPartitionAudit.lean",
        "Pollenomics.PlaybackPartition.request_sound",
        "playback-partition-axioms.txt",
    ),
    Audit(
        "Tests/Time/AgeWindowAudit.lean",
        "Pollenomics.pointCheck_sound",
        "age-window-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/SharedAgeAudit.lean",
        "Pollenomics.sharedAgeCheck_sound",
        "propagation-shared-age-axioms.txt",
    ),
    Audit(
        "Tests/Propagation/SharedAgeOrderAudit.lean",
        "Pollenomics.sharedAgeCheck_no_strict_cycle",
        "propagation-shared-age-order-axioms.txt",
    ),
    Audit(
        "Tests/Time/NativeCalendarOrderAudit.lean",
        "Pollenomics.nativeCalendarOrderCheck_sound",
        "native-calendar-order-axioms.txt",
    ),
    Audit(
        "Tests/Time/CeCalendarOrderAudit.lean",
        "Pollenomics.ce_calendar_order",
        "ce-calendar-order-axioms.txt",
    ),
    Audit(
        "Tests/Time/BceCalendarOrderAudit.lean",
        "Pollenomics.bce_calendar_order",
        "bce-calendar-order-axioms.txt",
    ),
    Audit(
        "Tests/Time/SampledOrderAudit.lean",
        "Pollenomics.sampledOrderCheck_sound",
        "sampled-order-axioms.txt",
    ),
    Audit(
        "Tests/Time/DepthGapAudit.lean",
        "Pollenomics.depthGap_feasible_iff_pairs",
        "depth-gap-feasibility-axioms.txt",
    ),
    Audit(
        "Tests/Time/DepthGapCertificateAudit.lean",
        "Pollenomics.depthGapCheck_sound",
        "depth-gap-certificate-axioms.txt",
    ),
    Audit(
        "Tests/Time/DepthGapMaximumAudit.lean",
        "Pollenomics.depthGapCheck_maximal",
        "depth-gap-maximum-axioms.txt",
    ),
    Audit(
        "Tests/Time/DepthAffineAudit.lean",
        "Pollenomics.depthAffine_feasible_iff_pairs",
        "depth-affine-feasibility-axioms.txt",
    ),
    Audit(
        "Tests/Time/DepthSlopeAudit.lean",
        "Pollenomics.depthSlope_feasible_iff_bounds",
        "depth-slope-feasibility-axioms.txt",
    ),
    Audit(
        "Tests/Time/DepthAffineCertificateAudit.lean",
        "Pollenomics.depthAffineCheck_sound",
        "depth-affine-certificate-axioms.txt",
    ),
    Audit(
        "Tests/Time/DepthConflictAudit.lean",
        "Pollenomics.depthConflictCheck_sound",
        "depth-conflict-axioms.txt",
    ),
    Audit(
        "Tests/Time/CrossCoreOrderBoundAudit.lean",
        "Pollenomics.crossOrder_exclusion_bound",
        "cross-core-order-bound-axioms.txt",
    ),
    Audit(
        "Tests/Time/CrossCoreOrderAudit.lean",
        "Pollenomics.crossOrderCheck_sound",
        "cross-core-order-axioms.txt",
    ),
    Audit(
        "Tests/Time/DepthOrderBoundAudit.lean",
        "Pollenomics.separated_chain_hitting_bound",
        "depth-order-bound-axioms.txt",
    ),
    Audit(
        "Tests/Time/DepthOrderCertificateAudit.lean",
        "Pollenomics.chronOrderCheck_sound",
        "depth-order-certificate-axioms.txt",
    ),
    Audit(
        "Tests/Time/DepthNecessityAudit.lean",
        "Pollenomics.bandNecessityCheck_sound",
        "depth-necessity-axioms.txt",
    ),
    Audit(
        "Tests/Time/DepthOrderSeparationAudit.lean",
        "Pollenomics.chron_separation_iff_all_choices",
        "depth-order-separation-axioms.txt",
    ),
    Audit(
        "Tests/Time/AgeOverlapAudit.lean",
        "Pollenomics.interval_overlap_iff",
        "age-overlap-axioms.txt",
    ),
    Audit(
        "Tests/Time/AgeContainmentAudit.lean",
        "Pollenomics.interval_contained_iff",
        "age-containment-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/ThreeTaxonNormalizationAudit.lean",
        "Pollenomics.threeTaxonCheck_sound",
        "three-taxon-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/SourcePanelCompositionAudit.lean",
        "Pollenomics.SourcePanel.checked_composition",
        "source-panel-composition-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/PPEBoxAudit.lean",
        "Pollenomics.ppeBoxCheck_sound",
        "ppe-box-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/PPEBoxVerdictAudit.lean",
        "Pollenomics.PPEBoxCommand.verdict_exact",
        "ppe-box-verdict-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/WeightedNormalizationAudit.lean",
        "Pollenomics.weightedNormalizationCheck_sound",
        "weighted-normalization-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/FinitePanelNormalizationAudit.lean",
        "Pollenomics.FinitePanelNormalization.panelCheck_sound",
        "finite-panel-check-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/FinitePanelProductivityScalingAudit.lean",
        "Pollenomics.FinitePanelNormalization.panelCheck_productivityScaled",
        "finite-panel-productivity-scaling-axioms.txt",
    ),
    Audit(
        "Tests/Methods/LOVE/SignedPanelClosureAudit.lean",
        "Pollenomics.LoveSignedPanel.check_closes",
        "love-signed-panel-closure-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/FinitePanelRationalClosureAudit.lean",
        "Pollenomics.FinitePanelNormalization.arbitrary_denominator_closure",
        "finite-panel-rational-closure-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/FinitePanelClosureAudit.lean",
        "Pollenomics.FinitePanelNormalization.common_denominator_closure",
        "finite-panel-closure-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/FinitePanelScalingAudit.lean",
        "Pollenomics.FinitePanelNormalization.panelCheck_scaled",
        "finite-panel-scaling-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/FinitePanelPermutationAudit.lean",
        "Pollenomics.FinitePanelNormalization.panelCheck_permuted",
        "finite-panel-permutation-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/FinitePanelForwardAudit.lean",
        "Pollenomics.FinitePanelNormalization.panel_inverse_forward",
        "finite-panel-forward-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/FinitePanelCountPositiveAudit.lean",
        "Pollenomics.FinitePanelNormalization.panel_count_total_positive",
        "finite-panel-count-positive-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/FinitePanelForwardPositiveAudit.lean",
        "Pollenomics.FinitePanelNormalization.panel_forward_total_positive",
        "finite-panel-forward-positive-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/FinitePanelUniquenessAudit.lean",
        "Pollenomics.FinitePanelNormalization.share_unique",
        "finite-panel-uniqueness-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/OwnerResamplingAudit.lean",
        "Pollenomics.resamplingCheck_sound",
        "owner-resampling-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/OwnerVarianceAudit.lean",
        "Pollenomics.resamplingVarianceCheck_sound",
        "owner-variance-axioms.txt",
    ),
    Audit(
        "Tests/Statistics/CrossedVarianceAudit.lean",
        "Pollenomics.CrossedVariance.Request.accepted_mathematics",
        "crossed-variance-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/NearestEvenCompleteAudit.lean",
        "Pollenomics.nearestEvenPercentCheck_complete",
        "reveals-nearest-even-complete-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/FiniteDirectionScalingAudit.lean",
        "Pollenomics.FiniteDirection.scaled_weighted_direction",
        "reveals-finite-direction-scaling-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/FiniteDirectionScaledIncreasingAudit.lean",
        "Pollenomics.FiniteDirection.increasingCheck_scaled_sound",
        "reveals-finite-direction-scaled-increasing-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/FiniteDirectionScaledDecreasingAudit.lean",
        "Pollenomics.FiniteDirection.decreasingCheck_scaled_sound",
        "reveals-finite-direction-scaled-decreasing-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/FiniteDirectionScaledEqualAudit.lean",
        "Pollenomics.FiniteDirection.equalCheck_scaled_sound",
        "reveals-finite-direction-scaled-equal-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/FiniteDirectionAudit.lean",
        "Pollenomics.FiniteDirection.increasingCheck_sound",
        "reveals-finite-direction-increasing-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/FiniteDirectionDecreasingAudit.lean",
        "Pollenomics.FiniteDirection.decreasingCheck_sound",
        "reveals-finite-direction-decreasing-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/FiniteDirectionEqualAudit.lean",
        "Pollenomics.FiniteDirection.equalCheck_sound",
        "reveals-finite-direction-equal-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/NearestEvenAudit.lean",
        "Pollenomics.nearestEvenPercentCheck_sound",
        "reveals-nearest-even-axioms.txt",
    ),
    Audit(
        "Tests/Time/InverseCalibrationAudit.lean",
        "Pollenomics.InverseCalibration.checked_branch",
        "inverse-calibration-branch-axioms.txt",
    ),
    Audit(
        "Tests/Time/AdjacentBracketAudit.lean",
        "Pollenomics.AdjacentBracket.check_sound",
        "adjacent-bracket-axioms.txt",
    ),
    Audit(
        "Tests/Time/AdjacentBracketUniqueAudit.lean",
        "Pollenomics.AdjacentBracket.check_unique",
        "adjacent-bracket-unique-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadJointWithdrawalOptimalAudit.lean",
        "Pollenomics.JointWithdrawal.jointCheck_sound",
        "sead-joint-withdrawal-optimal-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadJointWithdrawalRowsOptimalAudit.lean",
        "Pollenomics.JointWithdrawal.indexedJointCheck_sound",
        "sead-joint-withdrawal-rows-optimal-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadJointWithdrawalRowsTicksAudit.lean",
        "Pollenomics.JointWithdrawal.indexedJointCheck_ticks_sound",
        "sead-joint-withdrawal-rows-ticks-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadJointWithdrawalTicksAudit.lean",
        "Pollenomics.JointWithdrawal.jointCheck_ticks_sound",
        "sead-joint-withdrawal-ticks-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadJointWithdrawalPointwiseAudit.lean",
        "Pollenomics.JointWithdrawal.pointwise_survival",
        "sead-joint-withdrawal-pointwise-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadCoverNecessityStrictAudit.lean",
        "Pollenomics.SeadCoverNecessity.strictCheck_sound",
        "sead-cover-necessity-strict-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadCoverNecessityExclusiveAudit.lean",
        "Pollenomics.SeadCoverNecessity.exclusiveCheck_sound",
        "sead-cover-necessity-exclusive-axioms.txt",
    ),
    Audit(
        "Tests/Time/SeadCoverNecessityOptionalAudit.lean",
        "Pollenomics.SeadCoverNecessity.optionalCheck_sound",
        "sead-cover-necessity-optional-axioms.txt",
    ),
    Audit(
        "Tests/Data/CanonicalPairingAudit.lean",
        "Pollenomics.canonicalPairingCheck_sound",
        "canonical-pairing-axioms.txt",
    ),
    Audit(
        "Tests/Data/CanonicalKeyEquivalenceAudit.lean",
        "Pollenomics.canonical_key_equivalence",
        "canonical-key-equivalence-axioms.txt",
    ),
    Audit(
        "Tests/Data/Binary64Audit.lean",
        "Pollenomics.Binary64.check_sound",
        "binary64-axioms.txt",
    ),
    Audit(
        "Tests/Data/Binary64ZeroAudit.lean",
        "Pollenomics.Binary64.signed_zero",
        "binary64-signed-zero-axioms.txt",
    ),
    Audit(
        "Tests/Data/Binary64NonfiniteAudit.lean",
        "Pollenomics.Binary64.nonfinite_refused",
        "binary64-nonfinite-axioms.txt",
    ),
    Audit(
        "Tests/Time/LinearBracketAudit.lean",
        "Pollenomics.linearBracketCheck_sound",
        "linear-bracket-axioms.txt",
    ),
    Audit(
        "Tests/Time/LinearBracketUniqueAudit.lean",
        "Pollenomics.linearBracket_unique",
        "linear-bracket-unique-axioms.txt",
    ),
    Audit(
        "Tests/Time/LinearBracketUncertaintyNonnegativeAudit.lean",
        "Pollenomics.linearBracket_uncertainty_nonnegative",
        "linear-bracket-uncertainty-nonnegative-axioms.txt",
    ),
    Audit(
        "Tests/Time/LinearBracketValuesBetweenAudit.lean",
        "Pollenomics.linearBracket_values_between",
        "linear-bracket-values-between-axioms.txt",
    ),
    Audit(
        "Tests/Time/LinearBracketLowerEndpointAudit.lean",
        "Pollenomics.linearBracket_lower_endpoint",
        "linear-bracket-lower-endpoint-axioms.txt",
    ),
    Audit(
        "Tests/Time/LinearBracketUpperEndpointAudit.lean",
        "Pollenomics.linearBracket_upper_endpoint",
        "linear-bracket-upper-endpoint-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/DecimalResidualAudit.lean",
        "Pollenomics.decimalResidualCheck_sound",
        "decimal-residual-axioms.txt",
    ),
    Audit(
        "Tests/Methods/REVEALS/DecimalResidualVerdictAudit.lean",
        "Pollenomics.DecimalResidualCommand.verdict_exact",
        "decimal-residual-verdict-axioms.txt",
    ),
)

CONSUMER_ARGS = (
    "packages/bijux-pollenomics-dev/tests/lra_validation/joint_age_scenarios/test_source.py",
    "packages/bijux-pollenomics-dev/tests/lra_validation/joint_age_scenarios/test_geodesic_epoch.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/nordic_spatial_separation/test_certificate.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/shared_productivity/test_certificate.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/shared_productivity/test_transport.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/landclim_cereal_screen/test_source.py",
    "packages/bijux-pollenomics-dev/tests/essd_reproduction/test_swedish_axis_bounds.py",
    "packages/bijux-pollenomics-dev/tests/essd_reproduction/test_weighted_pooling_identity.py::test_actual_bokesjon_common_response_pooling",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_swedish_pollen_phase.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_owner_union_incidence.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_bussjosjon_binomial.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_swedish_denominator_support.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_owner_deletion.py",
    "packages/bijux-pollenomics-dev/tests/landscape_history/landclim/test_grouped_simplex.py",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_synthetic_onset_lags.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_count_score_targets.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/adna/test_aadr_evidence_witness.py",
    "packages/bijux-pollenomics-dev/tests/essd_reproduction/common_cover/test_count_bias.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_hellinger_panel_reweighting.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_paired_gain_audit.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_swedish_source_chronology.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/neotoma/test_native_measure_dispositions.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_count_dispositions.py::test_checked_native_window_dispositions_use_retained_sources",
    "packages/bijux-pollenomics-dev/tests/landscape_history/landclim/test_support_identity_witness.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/test_rootsi_landclim_support.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_swedish_score_integrity.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/test_swedish_owner_roster.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_swedish_owner_wrapper.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_anchor_share.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/neotoma/test_distance_interval_sensitivity.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/neotoma/test_landclim_point_coincidence.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_swedish_ridge_residual.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/adna/test_oldest_cattle.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/likelihood/test_shared_ppe_likelihood.py::test_fractional_source_count_is_not_rounded_to_an_integer",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/likelihood/test_shared_ppe_likelihood.py::test_exact_fractional_type_with_integer_value_remains_supported",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/uncertainty/test_two_taxon_counting.py::test_extended_precision_fractional_count_is_not_certified",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/uncertainty/test_measured_panel_counting.py::test_extended_precision_fractional_count_is_not_certified",
    "packages/bijux-pollenomics-dev/tests/source_completion/test_empd2.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_multisite_nested_axes.py",
    "packages/bijux-pollenomics/tests/unit/collection/sources/sead/acquisition/test_admission/test_join_success.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_checked_key_ranges.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/nordic/test_observed_roundoff_checker.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/nordic/test_represented_roundoff.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/nordic/test_baseline_donor_removal.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/nordic/test_baseline_method_consistency.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/nordic/test_represented_mixture.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/nordic/test_represented_mixture_account.py",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_neotoma_version_rosters.py",
    "packages/bijux-pollenomics/tests/unit/collection/sources/neotoma/resource_catalogue/reading/source_archive/selected/test_version_delta_null.py",
    "packages/bijux-pollenomics/tests/unit/collection/sources/neotoma/resource_catalogue/test_version_delta.py::test_frozen_null_wrapper_is_unresolved_and_not_an_id",
    "packages/bijux-pollenomics/tests/unit/collection/sources/neotoma/resource_catalogue/test_version_delta.py::test_frozen_malformed_chronology_wrappers_are_refused",
    "packages/bijux-pollenomics/tests/unit/collection/sources/neotoma/resource_catalogue/test_version_delta.py::test_frozen_duplicate_id_and_current_null_wrapper_are_refused",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_swedish_persistence_formal.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/nordic/test_swedish_persistence_support.py",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_swedish_codetection.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/neotoma/test_cereal_window_witness.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/neotoma/test_scoped_cereal_window_witness.py",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_categorical_effort.py",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_chronology_trace.py",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_chronology_ranking.py",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_chronology_path_count.py",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_chronology_score.py",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_deepest_resolution_plan.py",
    "packages/bijux-pollenomics-dev/tests/ci/formal/test_checker_branch_decisions.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_checked_pointwise_residual.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_captured_centres.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_checked_pointwise_field.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_checked_planar_mean_bounds.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_checked_radial_anchor_geometry.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_checked_radial_root_separation.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_checked_radial_root_enclosure.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_checked_radial_order.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_closed_cover.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_checked_closed_cover.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_captured_cover.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_angular_capacity.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_angular_mask.py",
    "packages/bijux-pollenomics-dev/tests/ci/formal/test_audit_partition.py",
    "packages/bijux-pollenomics-dev/tests/ci/formal/test_runtime_transfer.py",
    "packages/bijux-pollenomics-dev/tests/ci/formal/test_consumer_costs.py",
    "packages/bijux-pollenomics-dev/tests/ci/formal/test_checkout_transport.py",
    "packages/bijux-pollenomics-dev/tests/ci/formal/test_audit_shards.py",
    "packages/bijux-pollenomics-dev/tests/ci/formal/test_gate_sharding.py",
    "packages/bijux-pollenomics/tests/unit/collection/sources/neotoma/acquisition/client/test_download_scheduling.py",
    "packages/bijux-pollenomics/tests/unit/collection/sources/sead/acquisition/full/test_retry_budget_transport.py",
    "packages/bijux-pollenomics/tests/unit/adna/projects/sample_master/test_identity_resolution.py",
    "packages/bijux-pollenomics/tests/unit/adna/projects/sample_master/test_identity_resolution_retained.py",
    "packages/bijux-pollenomics/tests/unit/adna/projects/evidence/test_palmyra_calendar.py",
    "packages/bijux-pollenomics/tests/unit/reporting/adna/test_animal_foundation_outputs/test_readiness_boundaries.py::test_readiness_uses_exact_coverage_and_applicable_blockers",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/source_cases/test_cover_contract.py::test_public_source_case_regional_coverage_regression",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/source_cases/test_cover_contract.py::test_retained_v1_rehashed_regional_and_coverage_refusals",
    "packages/bijux-pollenomics/tests/unit/analysis/fieldwork/test_ranking_sensitivity.py",
    "packages/bijux-pollenomics/tests/unit/reporting/adna/public_outputs/test_chronology_assignment_confidence.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/inputs/test_point_age_request.py::test_native_point_membership_uses_canonical_decimal_bin_boundary",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/inputs/test_point_age_request.py::test_native_point_reader_preserves_numeric_tokens_and_refuses_duplicate_keys",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/inputs/test_point_age_request.py::test_native_point_reader_refuses_dataset_id_hidden_by_float_rounding",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/inputs/test_point_age_request.py::test_native_point_reader_refuses_identity_collisions_and_extreme_exponents",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/inputs/test_point_age_request.py::test_native_point_window_refuses_omitted_adjacent_owner",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/inputs/test_point_age_request.py::test_native_decimal_upper_edge_and_unrepresentable_values_refuse_safely",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/inputs/test_point_age_request.py::test_native_point_window_uses_exact_decimal_membership",
    "packages/bijux-pollenomics/tests/unit/collection/sources/sead/catalog/site_inventory/test_open_relative_period.py::test_partial_calendar_bounds_survive_public_source_population",
    "packages/bijux-pollenomics/tests/unit/collection/sources/sead/catalog/site_inventory/test_partial_relative_period.py",
    "packages/bijux-pollenomics/tests/unit/collection/sources/sead/catalog/site_inventory/test_partial_relative_period_retained.py",
    "packages/bijux-pollenomics/tests/unit/reporting/map_playback/test_source_chronology.py",
    "packages/bijux-pollenomics/tests/unit/reporting/source_chronology/test_validation.py",
    "packages/bijux-pollenomics/tests/unit/reporting/source_chronology/test_charcoal.py",
    "packages/bijux-pollenomics/tests/unit/reporting/map_document/browser_semantics/chronology/test_generic_temporal_identity.py",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_neotoma_first_observed.py::test_retained_betula_inventory_rejects_mutated_units_and_foreign_owner",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_neotoma_first_observed.py::test_named_export_custody_preserves_refusals_without_event_promotion",
    "packages/bijux-pollenomics/tests/unit/collection/sources/neotoma/workflow/test_review_population_accounting.py",
    "packages/bijux-pollenomics/tests/unit/collection/intake/test_worksheet_identity.py",
    "packages/bijux-pollenomics/tests/unit/analysis/propagation/candidates/test_exact_lag_threshold.py",
    "packages/bijux-pollenomics/tests/unit/analysis/propagation/network/test_duplicate_numeric_identity.py",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_series_coordinate_seed.py::test_positional_final_stage_collision_refuses_before_any_child",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_series_coordinate_seed.py::test_positional_collision_free_seed_replays_without_changing_historical_streams",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_single_site_delta_publication.py::test_narrow_peatland_uses_resolved_survival_difference",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_single_site_delta_publication.py::test_ordinary_peatland_and_unresolved_scale",
    "packages/bijux-pollenomics/tests/unit/collection/sources/sead/catalog/site_inventory/test_compound_periods.py",
    "packages/bijux-pollenomics/tests/unit/analysis/fieldwork/land_use/test_distance_precision.py",
    "packages/bijux-pollenomics/tests/unit/analysis/fieldwork/evidence_richness/test_human_sample_accounting.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra_validation/test_spatial/test_support.py::test_separation_encloses_represented_residual_in_both_orders",
    "packages/bijux-pollenomics/tests/unit/analysis/lra_validation/evaluation/test_scoring.py::test_evaluator_refuses_buffer_above_represented_separation",
    "packages/bijux-pollenomics/tests/unit/adna/species/homo_sapiens/test_location_conflicts.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_reveals_column_identity.py",
    "packages/bijux-pollenomics/tests/unit/adna/species/homo_sapiens/materialization/test_header_identity.py",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_forward.py::test_forward_validates_thin_annulus_relative_to_physical_area",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_forward.py::test_forward_refuses_shore_offset_rounded_to_boundary",
    "packages/bijux-pollenomics/tests/unit/adna/sources/test_archive_accession_families.py",
    "packages/bijux-pollenomics/tests/unit/adna/projects/sample_master/tables/test_horse_coordinate_axis.py",
    "packages/bijux-pollenomics/tests/unit/adna/projects/sample_master/recovery/test_archive_ownership.py",
    "packages/bijux-pollenomics/tests/unit/adna/projects/sample_master/recovery/test_coordinate_claims.py",
    "packages/bijux-pollenomics/tests/unit/collection/sources/landclim/data/test_coordinate_normalization.py",
    "packages/bijux-pollenomics/tests/unit/collection/spatial/test_representative_geometry_admission.py",
    "packages/bijux-pollenomics/tests/unit/collection/spatial/country_classification/test_topology_ownership.py",
    "packages/bijux-pollenomics/tests/unit/collection/sources/neotoma/country/test_site_geometry.py",
    "packages/bijux-pollenomics/tests/unit/collection/sources/raa/test_density_accounting.py",
    "packages/bijux-pollenomics/tests/unit/collection/sources/svar/test_capture.py",
    "packages/bijux-pollenomics/tests/unit/adna/sources/archive/ena/test_selector_ownership.py",
    "packages/bijux-pollenomics/tests/unit/adna/sources/archive/ena/test_fastq_inventory_positions.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_checked_angular_mask.py",
    "packages/bijux-pollenomics/tests/unit/collection/sources/aadr/test_json_identity.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/abborrtjarnen_age_ppe/test_uncertainty_screens.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/abborrtjarnen_age_ppe/grouped/test_attenuation.py",
    "packages/bijux-pollenomics/tests/unit/adna/species/homo_sapiens/materialization/test_moment_projection.py",
    "packages/bijux-pollenomics/tests/unit/adna/species/homo_sapiens/materialization/test_moment_compatibility.py",
    "packages/bijux-pollenomics/tests/unit/adna/workflow/adna_normalization/test_source_bound_locality_view.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/landclim/test_window_age_support.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/landclim/test_window_sample_support.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_reveals_direction_resolution.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/neotoma/test_optional_age_extrema.py",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_deepest_cardinality.py",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_depth_slope_interval.py",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_deepest_pollen.py::test_native_source_inventory_matches_readiness",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_deepest_pollen.py::test_checked_retained_and_adverse_completions",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_deepest_pollen.py::test_deepest_witness_protocol_rejects_changed_and_missing_rows",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_deepest_pollen.py::test_old_checker_acceptance_cannot_claim_witness_validation",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_deepest_pollen.py::test_single_checker_acceptance_cannot_claim_batch_validation",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_deepest_pollen.py::test_depth_diagnostics_refuses_a_later_batch_without_partial_results",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_deepest_pollen.py::test_source_depth_report_refuses_a_later_checker_rejection",
    "packages/bijux-pollenomics-dev/tests/ci/formal/test_bokesjon_certificate.py::test_actual_bokesjon_certificate_with_audited_checker",
    "packages/bijux-pollenomics-dev/tests/ci/formal/test_bokesjon_certificate.py::test_issued_receipt_refuses_stale_inputs_and_ignores_unrelated_changes",
    "packages/bijux-pollenomics-dev/tests/source_completion/test_swedish_training_leverage.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_radial_refinement.py::test_checked_mass_preserving_refinement",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_radial_refinement.py::test_checked_refinement_refuses_changed_totals",
    "packages/bijux-pollenomics-dev/tests/source_completion/test_nordic_joint_cover.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_temporal_support.py::test_checked_from_phase_consumer",
    "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_temporal_support.py::test_checked_retained_interval_coalescence",
    "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_temporal_support.py::test_checked_retained_gap_cardinality",
    "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_claim_cover.py::test_checked_retained_claim_covers",
    "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_cover_necessity.py::test_checked_retained_cover_necessity",
    "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_joint_withdrawal.py::test_checked_retained_joint_withdrawal",
    "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_joint_withdrawal_population.py::test_checked_retained_population",
    "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_claim_withdrawal.py::test_checked_retained_withdrawal_support",
    "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_phase_split.py::test_checked_retained_phase_splits",
    "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_single_split.py::test_checked_retained_single_splits",
    "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_coverage_credit.py::test_checked_retained_coverage_credits",
    "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_coverage_credit.py::test_checked_retained_grouped_coverage_credit",
    "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_coverage_bounds.py::test_checked_retained_coverage_bounds",
    "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_coverage_bounds.py::test_joint_allocation_witness",
    "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_coverage_bounds.py::test_joint_conservation_screen",
    "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_temporal_support.py::test_retained_source_coalescence_splits_attribution_and_from",
    "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_site_comparison.py::test_checked_retained_common_support",
    "packages/bijux-pollenomics-dev/tests/source_completion/adna/test_common_chronology_support.py::test_checked_maintained_common_support",
    "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_site_support.py",
    "packages/bijux-pollenomics/tests/unit/analysis/fieldwork/land_use/test_retained_proxy_directions.py::test_checked_retained_proxy_join_and_quality_counts",
    "packages/bijux-pollenomics/tests/unit/analysis/fieldwork/land_use/test_retained_proxy_directions.py::test_published_proxy_export_replays_pinned_source",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_age_support/abborrtjarnen_bacon/test_checked_adjacent_bracket.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_age_support/abborrtjarnen_bacon/test_checked_intcal_bracket.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_checked_binary64.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_age_support/abborrtjarnen_bacon/test_checked_calibration.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_age_support/abborrtjarnen_bacon/test_inverse_calibration.py",
    "packages/bijux-pollenomics-dev/tests/essd_reproduction/author_preparation_cells/test_cell_correspondence.py",
    "-c",
    "configs/pytest.ini",
    "-q",
    "-p",
    "no:cacheprovider",
    "-p",
    "bijux_pollenomics_dev.ci.formal.checker_observation",
    "packages/bijux-pollenomics-dev/tests/ci/formal/test_layout.py",
    "packages/bijux-pollenomics-dev/tests/landscape_history/landclim/test_directional_witness.py",
    "packages/bijux-pollenomics-dev/tests/landscape_history/landclim/test_cancellation_attribution.py",
    "packages/bijux-pollenomics-dev/tests/landscape_history/landclim/test_taxon_contraction.py::test_source_group_cancellation_with_compiled_checker",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_checked_krageholm_sensitivity.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/land_use/test_hyde_scenario_support.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/land_use/test_hyde_trajectory_sensitivity.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/land_use/test_hyde_shared_frontier.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_partial_panel_completion.py",
    "packages/bijux-pollenomics-dev/tests/essd_reproduction/test_shared_ppe_direction.py",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_checked_joint_propagation.py",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_counting_coverage.py::test_checked_draw_pairing_at_counting_review",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_wald_coverage_bounds.py::test_retained_wald_cases_with_compiled_checker",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_depth_chronology.py::test_compiled_depth_gap_certificate_checks_real_consumer",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_depth_chronology.py::test_compiled_affine_endpoint_witnesses_use_exact_source_depths",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_depth_chronology.py::test_compiled_affine_conflict_rejects_every_scaled_rational_slope",
    "packages/bijux-pollenomics-dev/tests/lra_validation/test_depth_chronology.py::test_compiled_depth_order_certifies_real_chains_and_rejects_touching",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_bussjosjon_inflow.py",
    "packages/bijux-pollenomics-dev/tests/lra_validation/chronology/test_cross_core_order.py",
    "packages/bijux-pollenomics-dev/tests/lra_validation/chronology/test_band_necessity.py",
    "packages/bijux-pollenomics-dev/tests/lra_validation/chronology/test_band_membership.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_checked_native_calendar_order.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra_validation/evaluation/observation_sources/test_sources.py::test_checked_native_row_ownership_at_public_reader",
    "packages/bijux-pollenomics-lra/tests/unit/provenance/test_extended_scalar_identity.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_shared_ppe_direction.py",
    "packages/bijux-pollenomics-dev/tests/scientific_replay/test_joint_site_current.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/uncertainty/test_joint_site_draws.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/normalization/test_joint_site_normalization.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_conditioned_love_covariance.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_large_conditioned_love_covariance.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_love_summary_overflow.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_reveals.py::test_constant_reveals_draws_have_zero_sd_in_result_and_csv",
    "packages/bijux-pollenomics-lra/tests/unit/dispersal/test_gpm_interval_precision.py",
    "packages/bijux-pollenomics-lra/tests/unit/dispersal/test_receiver_annulus.py",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_paired_handoff_integrity.py",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_paired_handoff_digests.py",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_analytical_partitioned_deposition.py",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_optimized_partitioned_deposition.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/execution/test_radial_support.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_forward_underflow.py",
    "packages/bijux-pollenomics-lra/tests/regression/workflows/test_checked_love_forward_mass.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_love_candidate_overflow.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_multinomial_support.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_joint_fixed_site_covariance.py",
    "packages/bijux-pollenomics-lra/tests/regression/workflows/test_checked_series_pairing.py",
    "packages/bijux-pollenomics-lra/tests/regression/workflows/test_checked_love_counts.py",
    "packages/bijux-pollenomics-lra/tests/regression/workflows/test_checked_love_equation.py",
    "packages/bijux-pollenomics-lra/tests/regression/workflows/test_retained_optimized_love.py",
    "packages/bijux-pollenomics-lra/tests/regression/workflows/test_love_regional_correction.py",
    "packages/bijux-pollenomics-lra/tests/regression/workflows/test_checked_love_conditioning.py",
    "packages/bijux-pollenomics-lra/tests/regression/workflows/test_checked_love_covariance.py",
    "packages/bijux-pollenomics-lra/tests/regression/workflows/test_checked_love_draw_accounting.py",
    "packages/bijux-pollenomics-lra/tests/regression/workflows/test_checked_love_ring_gate.py",
    "packages/bijux-pollenomics-lra/tests/regression/workflows/test_checked_reveals_normalization.py",
    "packages/bijux-pollenomics-lra/tests/regression/workflows/test_checked_reveals_weights.py",
    "packages/bijux-pollenomics-lra/tests/regression/workflows/test_checked_decimal_residual.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/outputs/test_normalization_evidence.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/outputs/test_three_taxon_reader.py",
    "packages/bijux-pollenomics-dev/tests/essd_reproduction/test_checked_se_triangle.py",
    "packages/bijux-pollenomics-dev/tests/essd_reproduction/test_finite_panel_normalization.py",
    "packages/bijux-pollenomics-lra/tests/regression/workflows/test_checked_finite_diagonal.py",
    "packages/bijux-pollenomics-lra/tests/regression/workflows/test_checked_finite_covariance.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_paired_radius.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_angular_coarsening.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_angular_robustness.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_angular_ratio.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_angular_joint.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_angular_optimal_face.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_angular_sector_range.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_angular_sector_partition.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_cereal_union_attainability.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_checked_cereal_union.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_checked_marginal_membership.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_krageholm_chronology_membership.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_checked_age_membership.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_point_membership_consumer.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_sampled_age_depth.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_checked_owner_resampling.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_checked_nearest_even.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_checked_finite_direction.py",
    "packages/bijux-pollenomics-dev/tests/essd_reproduction/pft_covariance/test_group_identification.py",
    "packages/bijux-pollenomics-dev/tests/essd_reproduction/pft_covariance/test_laminar_construction.py",
    "packages/bijux-pollenomics-dev/tests/essd_reproduction/pft_covariance/test_finite_draw_variance.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/literal_pair_trajectory/test_lake_gap.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_age_support/abborrtjarnen_bacon/test_sampling_clock.py::test_compiled_clock_on_retained_bacon_account",
    "packages/bijux-pollenomics-dev/tests/essd_reproduction/pft_covariance/test_bounded_population.py",
    "packages/bijux-pollenomics-dev/tests/essd_reproduction/pft_covariance/test_pairwise_covariance.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_owner_resampling_variance.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_owner_variance_checker_contract.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/test_author_site_crossed_variance.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ancient_three_taxon.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_sensitivity.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_ppe_box_bound_checker.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_three_taxon_checker.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_grain_resampling.py",
    "packages/bijux-pollenomics/tests/unit/adna/workflow/adna_normalization/test_normalized_evidence.py::AdnaNormalizationUnitTests::test_normalized_animal_samples_are_final_non_pollen_evidence",
    "packages/bijux-pollenomics/tests/unit/adna/workflow/adna_normalization/test_species_bundle_contract.py::AdnaNormalizationUnitTests::test_species_normalization_bundle_builds_project_and_study_summaries_for_horse",
    "packages/bijux-pollenomics/tests/unit/adna/projects/evidence/chronology/test_elapsed_age_evidence.py::test_complete_date_tokens_and_censored_claims_preserve_evidence",
    "packages/bijux-pollenomics/tests/unit/analysis/lra_validation/evaluation/observation_access/test_access.py::test_review_calendar_day_must_not_follow_utc_access_start",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_english_radial_order_certificate.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_english_distance_order.py",
    "packages/bijux-pollenomics/tests/unit/collection/sources/sead/evidence/test_partial_period_reconciliation.py",
    "packages/bijux-pollenomics/tests/unit/collection/sources/sead/evidence/test_partial_period_reconciliation_retained.py::test_retained_source_reconciliation_preserves_eleven_sole_label_sites",
    "packages/bijux-pollenomics/tests/unit/collection/sources/neotoma/chronology/test_quality.py",
    "packages/bijux-pollenomics/tests/unit/reporting/adna/public_outputs/test_country_scope_counts.py",
    "packages/bijux-pollenomics/tests/unit/reporting/adna/public_outputs/test_chronology_interval_boundaries.py",
    "packages/bijux-pollenomics/tests/unit/collection/sources/sead/acquisition/full/test_source_json_admission.py",
)


@dataclass(frozen=True)
class Checker:
    """Bind a Lake executable to its environment and required consumer tests."""

    binary: str
    module: str
    env: str
    tests: tuple[tuple[str, str], ...]


CHECKERS = (
    Checker(
        "sead-capture-posture-checker",
        "Pollenomics.Commands.Time.SeadCapturePosture",
        "BIJUX_LRA_SEAD_CAPTURE_POSTURE_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.ci.formal.test_checker_branch_decisions",
                "test_sead_capture_posture_matches_source_producer",
            ),
        ),
    ),
    Checker(
        "playback-partition-checker",
        "Pollenomics.Commands.Time.PlaybackPartition",
        "BIJUX_LRA_PLAYBACK_PARTITION_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.ci.formal.test_checker_branch_decisions",
                "test_playback_partition_matches_source_producer",
            ),
        ),
    ),
    Checker(
        "joint-age-scenario-checker",
        "Pollenomics.Commands.Propagation.JointAgeScenarios",
        "BIJUX_LRA_JOINT_AGE_SCENARIO_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.joint_age_scenarios.test_geodesic_epoch",
                "test_geodesic_epoch_uses_the_audited_joint_age_checker",
            ),
        ),
    ),
    Checker(
        "spatial-separation-checker",
        "Pollenomics.Commands.Statistics.SpatialSeparation",
        "BIJUX_LRA_SPATIAL_SEPARATION_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.nordic_spatial_separation.test_certificate",
                "test_retained_source_with_compiled_checker",
            ),
        ),
    ),
    Checker(
        "shared-productivity-checker",
        "Pollenomics.Commands.Statistics.SharedProductivity",
        "BIJUX_LRA_SHARED_PRODUCTIVITY_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.shared_productivity.test_certificate",
                "test_retained_source_rosters_and_compiled_certificates",
            ),
        ),
    ),
    Checker(
        "shared-transport-checker",
        "Pollenomics.Commands.Statistics.SharedTransport",
        "BIJUX_LRA_SHARED_TRANSPORT_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.shared_productivity.test_transport",
                "test_synthetic_transport_source_and_compiled_obstruction",
            ),
        ),
    ),
    Checker(
        "cereal-screen-checker",
        "Pollenomics.Commands.Data.CerealScreen",
        "BIJUX_LRA_CEREAL_SCREEN_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.landclim_cereal_screen.test_source",
                "test_native_map_and_archive_with_compiled_cereal_checker",
            ),
        ),
    ),
    Checker(
        "swedish-figure-bounds-checker",
        "Pollenomics.Commands.Statistics.SwedishFigureBounds",
        "BIJUX_LRA_SWEDISH_FIGURE_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.essd_reproduction.test_swedish_axis_bounds",
                "test_source_constants_and_weight_bound_with_compiled_checker",
            ),
        ),
    ),
    Checker(
        "swedish-pollen-phase-checker",
        "Pollenomics.Commands.Data.SwedishPollenPhase",
        "BIJUX_LRA_SWEDISH_POLLEN_PHASE_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.test_swedish_pollen_phase",
                "test_native_source_common_phase_partition_with_compiled_checker",
            ),
        ),
    ),
    Checker(
        "conditional-owner-incidence-checker",
        "Pollenomics.Commands.Data.ConditionalOwnerIncidence",
        "BIJUX_LRA_OWNER_INCIDENCE_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.bokesjon_pilot.test_owner_union_incidence",
                "test_retained_krag_owner_incidence_with_compiled_checker",
            ),
        ),
    ),
    Checker(
        "bus-binomial-checker",
        "Pollenomics.Commands.Methods.REVEALS.BusBinomial",
        "BIJUX_LRA_BUS_BINOMIAL_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.test_bussjosjon_binomial",
                "test_compiled_checker_accepts_source_law_and_refuses_tampering",
            ),
        ),
    ),
    Checker(
        "reveals-wald-coverage-checker",
        "Pollenomics.Commands.Methods.REVEALS.WaldCoverage",
        "BIJUX_LRA_REVEALS_WALD_COVERAGE_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_wald_coverage_bounds",
                "test_retained_wald_cases_with_compiled_checker",
            ),
        ),
    ),
    Checker(
        "denominator-envelope-checker",
        "Pollenomics.Commands.Statistics.DenominatorEnvelope",
        "BIJUX_LRA_DENOMINATOR_ENVELOPE_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.test_swedish_denominator_support",
                "test_source_common_denominator_certificates",
            ),
        ),
    ),
    Checker(
        "owner-deletion-checker",
        "Pollenomics.Commands.Methods.REVEALS.OwnerDeletion",
        "BIJUX_LRA_OWNER_DELETION_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.bokesjon_pilot.test_owner_deletion",
                "test_source_owner_deletion_runs_actual_consumer_and_checker",
            ),
        ),
    ),
    Checker(
        "grouped-simplex-checker",
        "Pollenomics.Commands.Statistics.GroupedSimplex",
        "BIJUX_LRA_GROUPED_SIMPLEX_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.landscape_history.landclim.test_grouped_simplex",
                "test_compiled_grouped_witness_binds_exact_cells",
            ),
        ),
    ),
    Checker(
        "onset-lag-checker",
        "Pollenomics.Commands.Propagation.OnsetLag",
        "BIJUX_LRA_ONSET_LAG_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_synthetic_onset_lags",
                "test_compiled_onset_lags_match_synthetic_consumers",
            ),
        ),
    ),
    Checker(
        "finite-median-checker",
        "Pollenomics.Commands.Statistics.FiniteMedian",
        "BIJUX_LRA_FINITE_MEDIAN_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.test_count_score_targets",
                "test_compiled_median_witness",
            ),
        ),
    ),
    Checker(
        "ring-cumulative-order-checker",
        "Pollenomics.Commands.Statistics.RadialOrder",
        "BIJUX_LRA_RING_CUMULATIVE_ORDER_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.test_english_radial_order_certificate",
                "test_compiled_ring_order_binds_pinned_receiver",
            ),
        ),
    ),
    Checker(
        "paired-outcome-checker",
        "Pollenomics.Commands.Statistics.PairedOutcome",
        "BIJUX_LRA_PAIRED_OUTCOME_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.test_paired_gain_audit",
                "test_compiled_paired_outcome_bounds_and_retained_profiles",
            ),
        ),
    ),
    Checker(
        "sead-source-key-ranges-checker",
        "Pollenomics.Commands.Source.Sead.SourceKeyRanges",
        "BIJUX_LRA_SEAD_SOURCE_KEY_RANGES_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_checked_key_ranges",
                "test_checker_accepts_canonical_and_empty_rosters",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_checked_key_ranges",
                "test_checker_refuses_invalid_ranges_and_rosters",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_checked_key_ranges",
                "test_retained_acquisition_roster",
            ),
        ),
    ),
    Checker(
        "bounded-population-variance-checker",
        "Pollenomics.Commands.Statistics.BoundedPopulationVariance",
        "BIJUX_LRA_BOUNDED_POPULATION_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.essd_reproduction.pft_covariance.test_bounded_population",
                "test_checked_pinned_population_screen",
            ),
        ),
    ),
    Checker(
        "observed-roundoff-checker",
        "Pollenomics.Commands.Statistics.ObservedRoundoff",
        "BIJUX_LRA_NORDIC_ROUNDOFF_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.nordic.test_observed_roundoff_checker",
                "test_checker_accepts_observed_operation_errors",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.nordic.test_observed_roundoff_checker",
                "test_left_fold_country_writer_and_certificate",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.nordic.test_observed_roundoff_checker",
                "test_checker_refuses_mutated_residual",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.nordic.test_observed_roundoff_checker",
                "test_checker_refuses_tolerance_and_empty_batches",
            ),
        ),
    ),
    Checker(
        "represented-mixture-checker",
        "Pollenomics.Commands.Statistics.RepresentedMixture",
        "BIJUX_LRA_NORDIC_REPRESENTED_MIXTURE_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.nordic.test_represented_mixture",
                "test_represented_mixture_checks_every_taxon_and_weight_sum",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.nordic.test_represented_mixture",
                "test_checker_refuses_changed_output_and_denominator",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.nordic.test_represented_mixture_account",
                "test_capture_checks_complete_roster_and_refusals",
            ),
        ),
    ),
    Checker(
        "pointwise-field-checker",
        "Pollenomics.Commands.Statistics.RadialDiscriminant",
        "BIJUX_LRA_POINTWISE_FIELD_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_checked_pointwise_field",
                "test_checked_pointwise_anchor_fraction",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_checked_pointwise_residual",
                "test_checked_pointwise_residual",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_captured_centres",
                "test_captured_centre_evidence",
            ),
        ),
    ),
    Checker(
        "radial-field-checker",
        "Pollenomics.Commands.Statistics.RadialFieldOrder",
        "BIJUX_LRA_RADIAL_FIELD_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_checked_planar_mean_bounds",
                "test_checked_planar_mean_bounds",
            ),
        ),
    ),
    Checker(
        "radial-geometry-checker",
        "Pollenomics.Commands.Statistics.RadialAnchorGeometry",
        "BIJUX_LRA_RADIAL_GEOMETRY_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_checked_radial_anchor_geometry",
                "test_checked_planar_radial_bounds",
            ),
        ),
    ),
    Checker(
        "radial-separation-checker",
        "Pollenomics.Commands.Statistics.RadialRootSeparation",
        "BIJUX_LRA_RADIAL_SEPARATION_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_checked_radial_root_separation",
                "test_checked_separated_radial_bounds",
            ),
        ),
    ),
    Checker(
        "radial-root-checker",
        "Pollenomics.Commands.Statistics.RadialRootEnclosure",
        "BIJUX_LRA_RADIAL_ROOT_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_checked_radial_root_enclosure",
                "test_checked_radial_root_enclosures",
            ),
        ),
    ),
    Checker(
        "radial-order-checker",
        "Pollenomics.Commands.Statistics.RadialMonotonicity",
        "BIJUX_LRA_RADIAL_ORDER_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_checked_radial_order",
                "test_checked_exact_radial_order",
            ),
        ),
    ),
    Checker(
        "closed-cover-checker",
        "Pollenomics.Commands.Statistics.ClosedCover",
        "BIJUX_LRA_CLOSED_COVER_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_captured_cover",
                "test_checked_captured_cover_and_refusals",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_checked_closed_cover",
                "test_checked_closed_cover",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_checked_closed_cover",
                "test_checked_distinct_cover_approaches",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_checked_closed_cover",
                "test_checker_refuses_changed_output_fractions",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_checked_closed_cover",
                "test_checked_rational_minimax_witnesses",
            ),
        ),
    ),
    Checker(
        "angular-mask-checker",
        "Pollenomics.Commands.Statistics.AngularMask",
        "BIJUX_LRA_ANGULAR_MASK_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_checked_angular_mask",
                "test_checked_boke_four_bearings_and_full_support",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_checked_angular_mask",
                "test_checked_fractional_cutoff_shared_contrast_and_forgery",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_checked_angular_mask",
                "test_opposing_taxon_masks_cannot_form_one_common_optimum",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_checked_angular_mask",
                "test_checked_asymmetric_capacity_bounds",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_checked_angular_mask",
                "test_checked_capacity_sensitivity",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_checked_angular_mask",
                "test_checked_declared_mass_segment",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_checked_angular_mask",
                "test_checked_mass_envelope",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_checked_angular_mask",
                "test_checked_mass_score_curves",
            ),
        ),
    ),
    Checker(
        "binary-grouping-checker",
        "Pollenomics.Commands.Statistics.BinaryGrouping",
        "BIJUX_LRA_BINARY_GROUPING_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.essd_reproduction.pft_covariance.test_group_identification",
                "test_source_certificates_and_printed_error_squares",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.essd_reproduction.pft_covariance.test_group_identification",
                "test_checker_rejects_changed_bits_duplicate_columns_and_missing_support",
            ),
        ),
    ),
    Checker(
        "conditional-moment-checker",
        "Pollenomics.Commands.Statistics.ConditionalMoment",
        "BIJUX_LRA_CONDITIONAL_MOMENT_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.abborrtjarnen_age_ppe.test_uncertainty_screens",
                "test_checked_retained_screens_and_adversarial_flags",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.abborrtjarnen_age_ppe.test_uncertainty_screens",
                "test_inclusive_tail_witness_and_strict_floor_checker",
            ),
        ),
    ),
    Checker(
        "finite-moment-checker",
        "Pollenomics.Commands.Time.FiniteMoment",
        "BIJUX_LRA_AADR_FINITE_MOMENT_CHECKER",
        (
            (
                "packages.bijux-pollenomics.tests.unit.adna.species.homo_sapiens.materialization.test_moment_projection",
                "test_checked_projection_refuses_arithmetic_tampering",
            ),
        ),
    ),
    Checker(
        "ridge-residual-checker",
        "Pollenomics.Commands.Statistics.RidgeResidual",
        "BIJUX_LRA_RIDGE_RESIDUAL_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.test_swedish_ridge_residual",
                "test_ridge_residual_protocol",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.test_swedish_ridge_residual",
                "test_replayed_swedish_fit",
            ),
        ),
    ),
    Checker(
        "anchor-share-checker",
        "Pollenomics.Commands.Statistics.AnchorShare",
        "BIJUX_LRA_ANCHOR_SHARE_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_anchor_share",
                "test_anchor_share_protocol",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_anchor_share",
                "test_source_anchor_shares_are_checked",
            ),
        ),
    ),
    Checker(
        "distance-intervals-checker",
        "Pollenomics.Commands.Data.DistanceIntervals",
        "BIJUX_LRA_DISTANCE_INTERVALS_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.neotoma.test_distance_interval_sensitivity",
                "test_distance_intervals_protocol",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.neotoma.test_distance_interval_sensitivity",
                "test_checked_source_sensitivity",
            ),
        ),
    ),
    Checker(
        "point-coincidence-checker",
        "Pollenomics.Commands.Data.PointCoincidence",
        "BIJUX_LRA_POINT_COINCIDENCE_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.neotoma.test_landclim_point_coincidence",
                "test_coincidence_checker_protocol",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.neotoma.test_landclim_point_coincidence",
                "test_source_coincidence_consumer",
            ),
        ),
    ),
    Checker(
        "interval-winners-checker",
        "Pollenomics.Commands.Time.IntervalWinners",
        "BIJUX_LRA_INTERVAL_WINNERS_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.adna.test_oldest_cattle",
                "test_interval_winner_protocol",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.adna.test_oldest_cattle",
                "test_retained_cattle_owners",
            ),
        ),
    ),
    Checker(
        "optional-age-extrema-checker",
        "Pollenomics.Commands.Time.OptionalAgeExtrema",
        "BIJUX_LRA_OPTIONAL_AGE_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.neotoma.test_optional_age_extrema",
                "test_signed_optional_extrema_follow_actual_consumer",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.neotoma.test_optional_age_extrema",
                "test_retained_neotoma_source_age_extrema",
            ),
        ),
    ),
    Checker(
        "deepest-cardinality-checker",
        "Pollenomics.Commands.Propagation.DeepestCardinality",
        "BIJUX_LRA_DEEPEST_CARDINALITY_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_deepest_cardinality",
                "test_counted_bounds_match_all_small_completions",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_deepest_cardinality",
                "test_counted_checker_rejects_forged_or_impossible_inputs",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_deepest_cardinality",
                "test_retained_135_cell_series_with_hypothetical_count",
            ),
        ),
    ),
    Checker(
        "rational-bounds-checker",
        "Pollenomics.Commands.Time.RationalBounds",
        "BIJUX_LRA_RATIONAL_BOUNDS_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_depth_slope_interval",
                "test_retained_rational_slope_intervals",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_depth_slope_interval",
                "test_negative_slope_only_ties_and_wrong_certificate",
            ),
        ),
    ),
    Checker(
        "chronology-path-count-checker",
        "Pollenomics.Commands.Time.ChronologyPathCount",
        "BIJUX_LRA_CHRONOLOGY_PATH_COUNT_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_chronology_path_count",
                "test_set_graph_mode_refuses_ambiguous_list_certificates",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_chronology_path_count",
                "test_set_graph_host_preserves_empty_and_unordered_graphs",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_chronology_path_count",
                "test_count_checker_rejects_altered_table_and_transition",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_chronology_path_count",
                "test_retained_count_is_checked_with_score_certificates",
            ),
        ),
    ),
    Checker(
        "chronology-ranking-checker",
        "Pollenomics.Commands.Time.ChronologyRanking",
        "BIJUX_LRA_CHRONOLOGY_RANKING_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_chronology_ranking",
                "test_strict_order_and_tie_controls",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_chronology_ranking",
                "test_retained_ranking_matches_six_source_pairs",
            ),
        ),
    ),
    Checker(
        "chronology-trace-checker",
        "Pollenomics.Commands.Time.ChronologyTraceCertificate",
        "BIJUX_LRA_CHRONOLOGY_TRACE_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_chronology_trace",
                "test_trace_rejects_changed_parent_rank_and_score",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_chronology_trace",
                "test_retained_six_node_recurrences",
            ),
        ),
    ),
    Checker(
        "native-roster-delta-checker",
        "Pollenomics.Commands.Data.NativeRosterDelta",
        "BIJUX_LRA_NEOTOMA_ROSTER_DELTA_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_neotoma_version_rosters",
                "test_retained_version_rosters_are_checked",
            ),
            (
                "packages.bijux-pollenomics.tests.unit.collection.sources.neotoma.resource_catalogue.reading.source_archive.selected.test_version_delta_null",
                "test_archive_comparison_preserves_unresolved_frozen_chronologies",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_neotoma_version_rosters",
                "test_retained_chronology_control_rosters_are_checked",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_neotoma_version_rosters",
                "test_checker_refuses_forged_chronology_control_partition",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_neotoma_version_rosters",
                "test_checker_refuses_missing_forged_and_duplicate_ids",
            ),
        ),
    ),
    Checker(
        "persistence-separation-checker",
        "Pollenomics.Commands.Time.PersistenceSeparation",
        "BIJUX_LRA_PERSISTENCE_SEPARATION_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_swedish_persistence_formal",
                "test_retained_persistence_separation",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_swedish_persistence_formal",
                "test_separation_refuses_wrong_site_equal_age_and_target_training",
            ),
        ),
    ),
    Checker(
        "fixed-cover-identity-checker",
        "Pollenomics.Commands.Data.FixedCoverIdentity",
        "BIJUX_LRA_FIXED_COVER_IDENTITY_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_captured_cover",
                "test_fixed_site_formal_identity",
            ),
        ),
    ),
    Checker(
        "pollen-categorical-detection-checker",
        "Pollenomics.Commands.Data.PollenCategoricalDetection",
        "BIJUX_LRA_POLLEN_CATEGORICAL_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_categorical_effort",
                "test_exact_model_matches_enumerated_categorical_draws",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_categorical_effort",
                "test_categorical_checker_refuses_invalid_and_changed_claims",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_categorical_effort",
                "test_retained_source_cli_keeps_model_and_witnesses_separate",
            ),
        ),
    ),
    Checker(
        "pollen-missing-completion-checker",
        "Pollenomics.Commands.Data.PollenMissingCompletion",
        "BIJUX_LRA_POLLEN_MISSING_COMPLETION_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_swedish_codetection",
                "test_missing_completion_checker_controls",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_swedish_codetection",
                "test_frequency_bounds_cover_the_complete_reported_sample_roster",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_swedish_codetection",
                "test_frequency_checker_refuses_forged_denominator_and_completions",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_swedish_codetection",
                "test_retained_missing_completion_support",
            ),
        ),
    ),
    Checker(
        "cereal-window-witness-checker",
        "Pollenomics.Commands.Data.CerealWindowWitness",
        "BIJUX_LRA_CEREAL_WINDOW_WITNESS_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.neotoma.test_cereal_window_witness",
                "test_actual_checker_accepts_source_pair_and_refuses_reidentified_controls",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.neotoma.test_cereal_window_witness",
                "test_repeated_physical_occurrence_cannot_be_aliased",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.neotoma.test_cereal_window_witness",
                "test_another_admitted_source_pair_is_accepted",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.neotoma.test_cereal_window_witness",
                "test_roster_absence_is_not_ecological_absence",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.neotoma.test_cereal_window_witness",
                "test_untrusted_checker_and_wrong_window_are_refused",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.neotoma.test_cereal_window_witness",
                "test_retained_roster_replays_from_native_source",
            ),
        ),
    ),
    Checker(
        "cereal-window-roster-checker",
        "Pollenomics.Commands.Data.CerealWindowWitness.Scoped",
        "BIJUX_LRA_CEREAL_WINDOW_ROSTER_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.neotoma.test_scoped_cereal_window_witness",
                "test_compiled_scoped_cereal_windows_keep_exact_edges_and_literal_scope",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.neotoma.test_scoped_cereal_window_witness",
                "test_compiled_scoped_cereal_checker_distinguishes_no_pair_empty_and_malformed",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.neotoma.test_scoped_cereal_window_witness",
                "test_compiled_scoped_cereal_checker_refuses_substituted_owners_and_occurrences",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.neotoma.test_scoped_cereal_window_witness",
                "test_source_cereal_witness_refuses_duplicate_native_occurrences_and_unpinned_binary",
            ),
        ),
    ),
    Checker(
        "pollen-codetection-checker",
        "Pollenomics.Commands.Data.PollenCodetection",
        "BIJUX_LRA_POLLEN_CODETECTION_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_swedish_codetection",
                "test_checker_refuses_forged_witness_roster_and_sample",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_swedish_codetection",
                "test_three_pair_witnesses_do_not_imply_a_common_sample",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_swedish_codetection",
                "test_joint_checker_rejects_forgery_and_keeps_legacy_protocol",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_swedish_codetection",
                "test_retained_swedish_source_witnesses_and_bin_identity",
            ),
        ),
    ),
    Checker(
        "chronology-score-certificate-checker",
        "Pollenomics.Commands.Time.ChronologyScoreCertificate",
        "BIJUX_LRA_CHRONOLOGY_SCORE_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_chronology_score",
                "test_retained_six_score_ranges_and_source_identity",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_chronology_score",
                "test_certificate_rejects_changed_bounds_edges_and_witness",
            ),
        ),
    ),
    Checker(
        "deepest-resolution-plan-checker",
        "Pollenomics.Commands.Propagation.DeepestResolutionPlan",
        "BIJUX_LRA_DEEPEST_PLAN_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_deepest_resolution_plan",
                "test_source_plans_with_compiled_checker",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_deepest_resolution_plan",
                "test_plan_checker_refuses_invalid_requests",
            ),
        ),
    ),
    Checker(
        "deepest-detection-checker",
        "Pollenomics.Commands.Propagation.DeepestDetection",
        "BIJUX_LRA_DEEPEST_DETECTION_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_deepest_pollen",
                "test_deepest_witness_protocol_rejects_changed_and_missing_rows",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_deepest_pollen",
                "test_checked_retained_and_adverse_completions",
            ),
        ),
    ),
    Checker(
        "spatial-refinement-checker",
        "Pollenomics.Commands.Statistics.SpatialRefinement",
        "BIJUX_LRA_SPATIAL_REFINEMENT_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_radial_refinement",
                "test_checked_mass_preserving_refinement",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.spatial_field_forward.test_radial_refinement",
                "test_checked_refinement_refuses_changed_totals",
            ),
        ),
    ),
    Checker(
        "joint-cover-checker",
        "Pollenomics.Commands.Statistics.JointCover",
        "BIJUX_LRA_JOINT_COVER_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.test_nordic_joint_cover",
                "test_compiled_common_weight_checker",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.test_nordic_joint_cover",
                "test_retained_nordic_joint_maxima",
            ),
        ),
    ),
    Checker(
        "sead-from-support-checker",
        "Pollenomics.Commands.Time.SeadFromSupport",
        "BIJUX_LRA_SEAD_FROM_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_temporal_support",
                "test_checked_from_phase_consumer",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_temporal_support",
                "test_retained_source_coalescence_splits_attribution_and_from",
            ),
        ),
    ),
    Checker(
        "sead-common-support-checker",
        "Pollenomics.Commands.Time.SeadCommonSupport",
        "BIJUX_LRA_SEAD_COMMON_SUPPORT_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_site_comparison",
                "test_checked_retained_common_support",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.adna.test_common_chronology_support",
                "test_checked_maintained_common_support",
            ),
        ),
    ),
    Checker(
        "sead-intervals-checker",
        "Pollenomics.Commands.Time.SeadIntervals",
        "BIJUX_LRA_SEAD_INTERVALS_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_temporal_support",
                "test_checked_retained_interval_coalescence",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_site_support",
                "test_checked_retained_window_support",
            ),
        ),
    ),
    Checker(
        "sead-window-checker",
        "Pollenomics.Commands.Time.SeadWindow",
        "BIJUX_LRA_SEAD_WINDOW_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_site_support",
                "test_checked_window_intersection",
            ),
        ),
    ),
    Checker(
        "sead-coverage-credit-checker",
        "Pollenomics.Commands.Time.SeadCoverageCredit",
        "BIJUX_LRA_SEAD_COVERAGE_CREDIT_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_coverage_credit",
                "test_checked_retained_coverage_credits",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_coverage_credit",
                "test_checked_retained_grouped_coverage_credit",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_coverage_bounds",
                "test_checked_retained_coverage_bounds",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_coverage_bounds",
                "test_joint_allocation_witness",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_coverage_bounds",
                "test_joint_conservation_screen",
            ),
        ),
    ),
    Checker(
        "sead-single-split-checker",
        "Pollenomics.Commands.Time.SeadSingleSplit",
        "BIJUX_LRA_SEAD_SINGLE_SPLIT_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_single_split",
                "test_checked_retained_single_splits",
            ),
        ),
    ),
    Checker(
        "sead-phase-split-checker",
        "Pollenomics.Commands.Time.SeadPhaseSplit",
        "BIJUX_LRA_SEAD_PHASE_SPLIT_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_phase_split",
                "test_checked_retained_phase_splits",
            ),
        ),
    ),
    Checker(
        "sead-claim-withdrawal-checker",
        "Pollenomics.Commands.Time.SeadClaimWithdrawal",
        "BIJUX_LRA_SEAD_CLAIM_WITHDRAWAL_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_claim_withdrawal",
                "test_checked_retained_withdrawal_support",
            ),
        ),
    ),
    Checker(
        "sead-claim-cover-checker",
        "Pollenomics.Commands.Time.SeadClaimCover",
        "BIJUX_LRA_SEAD_CLAIM_COVER_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_claim_cover",
                "test_checked_retained_claim_covers",
            ),
        ),
    ),
    Checker(
        "sead-gap-cardinality-checker",
        "Pollenomics.Commands.Time.SeadGapCardinality",
        "BIJUX_LRA_SEAD_GAP_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_temporal_support",
                "test_checked_retained_gap_cardinality",
            ),
        ),
    ),
    Checker(
        "swedish-vegetation-checker",
        "Pollenomics.Commands.Data.SwedishVegetation",
        "BIJUX_LRA_SWEDISH_VEGETATION_CHECKER",
        (
            (
                "packages.bijux-pollenomics.tests.unit.analysis.fieldwork.land_use.test_retained_proxy_directions",
                "test_checked_retained_proxy_join_and_quality_counts",
            ),
        ),
    ),
    Checker(
        "hyde-shared-frontier-checker",
        "Pollenomics.Commands.Data.HydeSharedFrontier",
        "BIJUX_LRA_HYDE_SHARED_FRONTIER_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.land_use.test_hyde_shared_frontier",
                "test_retained_shared_frontier_and_cli",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.land_use.test_hyde_shared_frontier",
                "test_all_supported_budgets_and_source_refusals",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.land_use.test_hyde_shared_frontier",
                "test_checker_rejects_incomplete_frontier_and_forged_histories",
            ),
        ),
    ),
    Checker(
        "hyde-trajectory-checker",
        "Pollenomics.Commands.Data.HydeTrajectories",
        "BIJUX_LRA_HYDE_TRAJECTORY_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.land_use.test_hyde_trajectory_sensitivity",
                "test_compiled_trajectory_checker_controls",
            ),
        ),
    ),
    Checker(
        "hyde-scenario-support-checker",
        "Pollenomics.Commands.Data.HydeScenarioSupport",
        "BIJUX_LRA_HYDE_SCENARIO_SUPPORT_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.land_use.test_hyde_scenario_support",
                "test_compiled_checker_validates_aligned_points",
            ),
        ),
    ),
    Checker(
        "two-taxon-ratio-checker",
        "Pollenomics.Commands.Methods.REVEALS.TwoTaxonResponseRatio",
        "BIJUX_LRA_TWO_TAXON_RATIO_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.test_checked_krageholm_sensitivity",
                "test_working_profile_refuses_unresolved_represented_direction",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.test_checked_krageholm_sensitivity",
                "test_working_profile_refuses_checked_scenario_sign_mismatch",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.test_checked_krageholm_sensitivity",
                "test_working_response_ratio_box_matches_reveals_consumer",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.test_checked_krageholm_sensitivity",
                "test_window_profiles_bind_the_inputs_consumed",
            ),
        ),
    ),
    Checker(
        "krageholm-panel-checker",
        "Pollenomics.Commands.Data.KrageholmPanel",
        "BIJUX_LRA_KRAGEHOLM_PANEL_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.test_checked_krageholm_sensitivity",
                "test_source_roster_and_displayed_count_direction",
            ),
        ),
    ),
    Checker(
        "two-taxon-relabel-checker",
        "Pollenomics.Commands.Methods.REVEALS.TwoTaxonRelabel",
        "BIJUX_LRA_TWO_TAXON_RELABEL_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.test_checked_krageholm_sensitivity",
                "test_relabel_witnesses_are_allocated_to_source_owners",
            ),
        ),
    ),
    Checker(
        "sead-joint-withdrawal-checker",
        "Pollenomics.Commands.Time.SeadJointWithdrawal",
        "BIJUX_LRA_SEAD_JOINT_WITHDRAWAL_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_joint_withdrawal",
                "test_checked_retained_joint_withdrawal",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_joint_withdrawal_population",
                "test_checked_retained_population",
            ),
        ),
    ),
    Checker(
        "sead-cover-necessity-checker",
        "Pollenomics.Commands.Time.SeadCoverNecessity",
        "BIJUX_LRA_SEAD_COVER_NECESSITY_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_cover_necessity",
                "test_checked_retained_cover_necessity",
            ),
        ),
    ),
    Checker(
        "binary64-checker",
        "Pollenomics.Commands.Data.Binary64",
        "BIJUX_LRA_BINARY64_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.bokesjon_pilot.test_checked_binary64",
                "test_bokesjon_float_fields_and_binary64_boundaries",
            ),
        ),
    ),
    Checker(
        "inverse-calibration-checker",
        "Pollenomics.Commands.Time.InverseCalibration",
        "BIJUX_LRA_INVERSE_CALIBRATION_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_age_support.abborrtjarnen_bacon.test_inverse_calibration",
                "test_inverse_calibration_branch",
            ),
        ),
    ),
    Checker(
        "adjacent-bracket-checker",
        "Pollenomics.Commands.Time.AdjacentBracket",
        "BIJUX_LRA_ADJACENT_BRACKET_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_age_support.abborrtjarnen_bacon.test_checked_adjacent_bracket",
                "test_checked_adjacent_brackets",
            ),
        ),
    ),
    Checker(
        "linear-bracket-checker",
        "Pollenomics.Commands.Time.LinearBracket",
        "BIJUX_LRA_INTCAL_LINEAR_BRACKET_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_age_support.abborrtjarnen_bacon.test_checked_intcal_bracket",
                "test_observer_output_matches_exact_linear_bracket",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_age_support.abborrtjarnen_bacon.test_checked_calibration",
                "test_both_checkers_bind_the_observer",
            ),
        ),
    ),
    Checker(
        "love-finite-covariance-checker",
        "Pollenomics.Commands.Methods.LOVE.FiniteCovariance",
        "BIJUX_LRA_FINITE_COVARIANCE_CHECKER",
        (
            (
                "packages.bijux-pollenomics-lra.tests.regression.workflows.test_checked_finite_covariance",
                "test_actual_conditioned_finite_covariance_witness",
            ),
            (
                "packages.bijux-pollenomics-lra.tests.unit.reconstruction.test_paired_radius",
                "test_actual_shared_love_result_and_real_gram_checker",
            ),
            (
                "packages.bijux-pollenomics-lra.tests.regression.workflows.test_checked_finite_covariance",
                "test_larger_taxon_axis_uses_one_retained_population",
            ),
            (
                "packages.bijux-pollenomics-lra.tests.regression.workflows.test_checked_finite_covariance",
                "test_love_workflow_full_covariance_matches_finite_certificate",
            ),
            (
                "packages.bijux-pollenomics-lra.tests.regression.workflows.test_checked_finite_covariance",
                "test_row_sums_follow_represented_conditioned_closure_residuals",
            ),
            (
                "packages.bijux-pollenomics-lra.tests.regression.workflows.test_checked_finite_covariance",
                "test_conditioned_covariance_cross_product_scales_match",
            ),
        ),
    ),
    Checker(
        "rootsi-landclim-support-checker",
        "Pollenomics.Commands.Data.RootsiLandClimSupport",
        "BIJUX_LRA_ROOTSI_LANDCLIM_SUPPORT_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.test_rootsi_landclim_support",
                "test_compiled_rootsi_support_on_published_metadata",
            ),
        ),
    ),
    Checker(
        "support-sign-reversal-checker",
        "Pollenomics.Commands.Statistics.SupportSignReversal",
        "BIJUX_LRA_LANDCLIM_SUPPORT_SIGN_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.landscape_history.landclim.test_support_identity_witness",
                "test_compiled_support_signs_on_retained_cells",
            ),
        ),
    ),
    Checker(
        "love-signed-panel-checker",
        "Pollenomics.Commands.Methods.LOVE.SignedPanel",
        "BIJUX_LRA_LOVE_SIGNED_PANEL_CHECKER",
        (
            (
                "packages.bijux-pollenomics-lra.tests.regression.workflows.test_checked_love_equation",
                "test_signed_panel_closure_on_actual_love_consumer",
            ),
        ),
    ),
    Checker(
        "accepted-event-clock-checker",
        "Pollenomics.Commands.Statistics.AcceptedEventClock",
        "BIJUX_LRA_BACON_EVENT_CLOCK_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_age_support.abborrtjarnen_bacon.test_sampling_clock",
                "test_compiled_clock_on_retained_bacon_account",
            ),
        ),
    ),
    Checker(
        "shared-lake-gap-checker",
        "Pollenomics.Commands.Statistics.SharedLakeGap",
        "BIJUX_LRA_SHARED_LAKE_GAP_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.literal_pair_trajectory.test_lake_gap",
                "test_compiled_shared_gap_on_retained_lake_intervals",
            ),
        ),
    ),
    Checker(
        "window-reassignment-checker",
        "Pollenomics.Commands.Statistics.WindowReassignment",
        "BIJUX_LRA_WINDOW_REASSIGNMENT_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.test_swedish_source_chronology",
                "test_compiled_reassignment_bounds_from_retained_aggregates",
            ),
        ),
    ),
    Checker(
        "native-measure-disposition-checker",
        "Pollenomics.Commands.Data.NativeMeasureDisposition",
        "BIJUX_LRA_NATIVE_MEASURE_DISPOSITION_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.neotoma.test_native_measure_dispositions",
                "test_compiled_native_measure_first_failure_on_pinned_rows",
            ),
        ),
    ),
    Checker(
        "aadr-evidence-checker",
        "Pollenomics.Commands.Data.AadrEvidence",
        "BIJUX_LRA_AADR_EVIDENCE_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.adna.test_aadr_evidence_witness",
                "test_checked_aadr_report_claims_and_source_witnesses",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.adna.test_aadr_evidence_witness",
                "test_checked_aadr_retained_population",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.adna.test_aadr_evidence_witness",
                "test_checker_rejects_contradictory_claims",
            ),
        ),
    ),
    Checker(
        "disposition-checker",
        "Pollenomics.Commands.Data.Disposition",
        "BIJUX_LRA_AUTHOR_DISPOSITION_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.bokesjon_pilot.test_count_dispositions",
                "test_checked_native_window_dispositions_use_retained_sources",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.essd_reproduction.author_preparation_cells.test_cell_correspondence",
                "test_checked_disposition_ledger_adversaries",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.essd_reproduction.author_preparation_cells.test_cell_correspondence",
                "test_checked_priority_overlap_and_per_record_retention",
            ),
        ),
    ),
    Checker(
        "love-finite-diagonal-checker",
        "Pollenomics.Commands.Methods.LOVE.FiniteDiagonal",
        "BIJUX_LRA_FINITE_DIAGONAL_CHECKER",
        (
            (
                "packages.bijux-pollenomics-lra.tests.regression.workflows.test_checked_finite_diagonal",
                "test_actual_love_finite_diagonal_witness",
            ),
        ),
    ),
    Checker(
        "conditional-union-checker",
        "Pollenomics.Commands.Data.ConditionalUnion",
        "BIJUX_LRA_CEREAL_UNION_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.bokesjon_pilot.test_checked_cereal_union",
                "test_krag_conditional_cereal_union_shadow",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.bokesjon_pilot.test_checked_cereal_union",
                "test_finite_owner_union_uses_retained_rows_and_declared_capacity",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.bokesjon_pilot.test_checked_cereal_union",
                "test_finite_owner_checker_refuses_changed_owner_bounds_and_protocol",
            ),
        ),
    ),
    Checker(
        "se-triangle-checker",
        "Pollenomics.Commands.Statistics.StandardErrorTriangle",
        "BIJUX_LRA_SE_TRIANGLE_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.essd_reproduction.test_checked_se_triangle",
                "test_retained_swedish_triangle_envelopes",
            ),
        ),
    ),
    Checker(
        "directional-cancellation-checker",
        "Pollenomics.Commands.Statistics.DirectionalCancellation",
        "BIJUX_LRA_DIRECTIONAL_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.landscape_history.landclim.test_directional_witness",
                "test_retained_directional_cancellation_checker",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.landscape_history.landclim.test_cancellation_attribution",
                "test_retained_matched_cancellation_with_compiled_checker",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.landscape_history.landclim.test_taxon_contraction",
                "test_source_group_cancellation_with_compiled_checker",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.abborrtjarnen_age_ppe.grouped.test_attenuation",
                "test_retained_directional_checker_and_identity",
            ),
        ),
    ),
    Checker(
        "marginal-window-checker",
        "Pollenomics.Commands.Time.MarginalWindow",
        "BIJUX_LRA_MARGINAL_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.landclim.test_window_age_support",
                "test_conditional_window_extrema_and_boundary_controls",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.landclim.test_window_age_support",
                "test_retained_source_window_age_support",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.bokesjon_pilot.test_checked_marginal_membership",
                "test_krag_native_marginal_membership",
            ),
        ),
    ),
    Checker(
        "age-window-checker",
        "Pollenomics.Commands.Time.AgeWindow",
        "BIJUX_LRA_AGE_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.ci.formal.test_checker_branch_decisions",
                "test_age_window_branch_decisions",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.ci.formal.test_bokesjon_certificate",
                "test_actual_bokesjon_certificate_with_audited_checker",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.bokesjon_pilot.test_checked_age_membership",
                "test_bokesjon_native_point_membership_shadow",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.bokesjon_pilot.test_krageholm_chronology_membership",
                "test_krag_landclim_point_ownership_with_compiled_checker",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.bokesjon_pilot.test_point_membership_consumer",
                "test_compiled_checker_runs_through_actual_product_consumer",
            ),
        ),
    ),
    Checker(
        "propagation-shared-age-checker",
        "Pollenomics.Commands.Propagation.SharedAge",
        "BIJUX_LRA_PROPAGATION_AGE_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_checked_joint_propagation",
                "test_compiled_shared_age_checker_matches_joint_path",
            ),
        ),
    ),
    Checker(
        "native-calendar-order-checker",
        "Pollenomics.Commands.Time.NativeCalendarOrder",
        "BIJUX_LRA_NATIVE_CALENDAR_ORDER_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_checked_native_calendar_order",
                "test_compiled_calendar_order_matches_sead_consumer",
            ),
        ),
    ),
    Checker(
        "sampled-order-checker",
        "Pollenomics.Commands.Time.SampledOrder",
        "BIJUX_LRA_BOKE_SAMPLED_ORDER_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.bokesjon_pilot.test_sampled_age_depth",
                "test_compiled_sampled_order_consumer",
            ),
        ),
    ),
    Checker(
        "depth-gap-checker",
        "Pollenomics.Commands.Time.DepthGap",
        "BIJUX_LRA_DEPTH_GAP_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_depth_chronology",
                "test_compiled_depth_gap_certificate_checks_real_consumer",
            ),
        ),
    ),
    Checker(
        "depth-affine-checker",
        "Pollenomics.Commands.Time.DepthAffine",
        "BIJUX_LRA_DEPTH_AFFINE_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_depth_chronology",
                "test_compiled_affine_endpoint_witnesses_use_exact_source_depths",
            ),
        ),
    ),
    Checker(
        "depth-conflict-checker",
        "Pollenomics.Commands.Time.DepthConflict",
        "BIJUX_LRA_DEPTH_CONFLICT_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_depth_chronology",
                "test_compiled_affine_conflict_rejects_every_scaled_rational_slope",
            ),
        ),
    ),
    Checker(
        "cross-core-order-checker",
        "Pollenomics.Commands.Time.CrossCoreOrder",
        "BIJUX_LRA_CROSS_CORE_ORDER_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.chronology.test_cross_core_order",
                "test_compiled_order_checker_binds_retained_witness_and_rejects_mutations",
            ),
        ),
    ),
    Checker(
        "depth-order-checker",
        "Pollenomics.Commands.Time.DepthOrder",
        "BIJUX_LRA_DEPTH_ORDER_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.landclim.test_window_sample_support",
                "test_compiled_sample_count_support_for_retained_and_synthetic_windows",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_depth_chronology",
                "test_compiled_depth_order_certifies_real_chains_and_rejects_touching",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.chronology.test_band_membership",
                "test_compiled_membership_witnesses_bind_retained_chains",
            ),
        ),
    ),
    Checker(
        "depth-necessity-checker",
        "Pollenomics.Commands.Time.DepthNecessity",
        "BIJUX_LRA_DEPTH_NECESSITY_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.chronology.test_band_necessity",
                "test_compiled_necessity_checker_binds_retained_sites_and_refuses_mutations",
            ),
        ),
    ),
    Checker(
        "love-covariance-checker",
        "Pollenomics.Commands.Methods.LOVE.Covariance",
        "BIJUX_LRA_COVARIANCE_CHECKER",
        (
            (
                "packages.bijux-pollenomics-lra.tests.regression.workflows.test_checked_love_covariance",
                "test_actual_love_covariance_has_exact_three_draw_gram_witness",
            ),
        ),
    ),
    Checker(
        "hellinger-panel-checker",
        "Pollenomics.Commands.Statistics.HellingerPanel",
        "BIJUX_LRA_HELLINGER_PANEL_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.test_hellinger_panel_reweighting",
                "test_checked_panel_reweighting_on_actual_barycentre",
            ),
        ),
    ),
    Checker(
        "love-grouped-conditioning-checker",
        "Pollenomics.Commands.Methods.LOVE.GroupedConditioning",
        "BIJUX_LRA_LOVE_GROUPED_CONDITIONING_CHECKER",
        (
            (
                "packages.bijux-pollenomics-lra.tests.regression.workflows.test_checked_love_conditioning",
                "test_grouped_conditioning_on_actual_love_consumer",
            ),
        ),
    ),
    Checker(
        "love-conditioning-checker",
        "Pollenomics.Commands.Methods.LOVE.Conditioning",
        "BIJUX_LRA_CONDITIONING_CHECKER",
        (
            (
                "packages.bijux-pollenomics-lra.tests.regression.workflows.test_checked_love_conditioning",
                "test_actual_love_retains_raw_draws_and_checks_conditioned_axis",
            ),
        ),
    ),
    Checker(
        "love-draw-accounting-checker",
        "Pollenomics.Commands.Methods.LOVE.DrawAccounting",
        "BIJUX_LRA_DRAW_ACCOUNTING_CHECKER",
        (
            (
                "packages.bijux-pollenomics-lra.tests.regression.workflows.test_checked_love_draw_accounting",
                "test_actual_and_one_survivor_accounting",
            ),
        ),
    ),
    Checker(
        "love-regional-correction-checker",
        "Pollenomics.Commands.Methods.LOVE.RegionalCorrection",
        "BIJUX_LRA_REGIONAL_CORRECTION_CHECKER",
        (
            (
                "packages.bijux-pollenomics-lra.tests.regression.workflows.test_love_regional_correction",
                "test_retained_love_regional_corrections",
            ),
        ),
    ),
    Checker(
        "love-forward-mass-checker",
        "Pollenomics.Commands.Methods.LOVE.ForwardMass",
        "BIJUX_LRA_FORWARD_MASS_CHECKER",
        (
            (
                "packages.bijux-pollenomics-lra.tests.regression.workflows.test_checked_love_forward_mass",
                "test_c0024_forward_mass_and_axis_binding",
            ),
        ),
    ),
    Checker(
        "love-equation-checker",
        "Pollenomics.Commands.Methods.LOVE.Equation",
        "BIJUX_LRA_LOVE_EQUATION_CHECKER",
        (
            (
                "packages.bijux-pollenomics-lra.tests.regression.workflows.test_checked_love_equation",
                "test_signed_equation_checks_actual_love_and_retained_r",
            ),
        ),
    ),
    Checker(
        "love-ring-gate-checker",
        "Pollenomics.Commands.Methods.LOVE.RingGate",
        "BIJUX_LRA_RING_GATE_CHECKER",
        (
            (
                "packages.bijux-pollenomics-lra.tests.regression.workflows.test_checked_love_ring_gate",
                "test_real_love_ring_gate_and_serialized_status",
            ),
        ),
    ),
    Checker(
        "normalization-checker",
        "Pollenomics.Commands.Methods.REVEALS.Normalization",
        "BIJUX_LRA_NORMALIZATION_CHECKER",
        (
            (
                "packages.bijux-pollenomics-lra.tests.regression.workflows.test_checked_reveals_normalization",
                "test_exact_normalization_shadows_real_reveals",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.essd_reproduction.test_weighted_pooling_identity",
                "test_actual_bokesjon_common_response_pooling",
            ),
        ),
    ),
    Checker(
        "finite-panel-normalization-checker",
        "Pollenomics.Commands.Methods.REVEALS.FinitePanelNormalization",
        "BIJUX_LRA_FINITE_PANEL_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.essd_reproduction.test_finite_panel_normalization",
                "test_retained_abborrtjarnen_two_taxon_inverse_forward",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.essd_reproduction.test_finite_panel_normalization",
                "test_exact_panel_controls_and_bounded_refusal",
            ),
        ),
    ),
    Checker(
        "three-taxon-normalization-checker",
        "Pollenomics.Commands.Methods.REVEALS.ThreeTaxonNormalization",
        "BIJUX_LRA_THREE_TAXON_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.bokesjon_pilot.test_three_taxon_checker",
                "test_actual_source_and_compiled_checker",
            ),
            (
                "packages.bijux-pollenomics.tests.unit.analysis.lra.outputs.test_three_taxon_reader",
                "test_compiled_checker_reopens_real_product",
            ),
        ),
    ),
    Checker(
        "ppe-box-checker",
        "Pollenomics.Commands.Methods.REVEALS.PPEBox",
        "BIJUX_LRA_PPE_BOX_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.bokesjon_pilot.test_ppe_box_bound_checker",
                "test_actual_boke_products_and_compiled_box_checker",
            ),
        ),
    ),
    Checker(
        "weighted-normalization-checker",
        "Pollenomics.Commands.Methods.REVEALS.WeightedNormalization",
        "BIJUX_LRA_WEIGHTED_CHECKER",
        (
            (
                "packages.bijux-pollenomics-lra.tests.regression.workflows.test_checked_reveals_weights",
                "test_weighted_checker_accepts_only_the_declared_ratio",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.essd_reproduction.test_weighted_pooling_identity",
                "test_actual_bokesjon_common_response_pooling",
            ),
        ),
    ),
    Checker(
        "reveals-finite-direction-checker",
        "Pollenomics.Commands.Methods.REVEALS.FiniteDirection",
        "BIJUX_LRA_FINITE_DIRECTION_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.ci.formal.test_checker_branch_decisions",
                "test_finite_direction_branch_decisions",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.test_checked_finite_direction",
                "test_finite_direction_checker_matches_exact_consumer",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.test_checked_finite_direction",
                "test_finite_direction_checker_preserves_positive_common_scales",
            ),
        ),
    ),
    Checker(
        "reveals-nearest-even-checker",
        "Pollenomics.Commands.Methods.REVEALS.NearestEven",
        "BIJUX_LRA_REVEALS_NEAREST_EVEN_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.bokesjon_pilot.test_checked_nearest_even",
                "test_retained_rounding_and_boundaries",
            ),
        ),
    ),
    Checker(
        "decimal-residual-checker",
        "Pollenomics.Commands.Methods.REVEALS.DecimalResidual",
        "BIJUX_LRA_DECIMAL_CHECKER",
        (
            (
                "packages.bijux-pollenomics-lra.tests.regression.workflows.test_checked_decimal_residual",
                "test_decimal_residual_inclusive_bound_and_refusals",
            ),
        ),
    ),
    Checker(
        "owner-resampling-checker",
        "Pollenomics.Commands.Statistics.OwnerResampling",
        "BIJUX_LRA_RESAMPLING_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.bokesjon_pilot.test_checked_owner_resampling",
                "test_source_owner_resampling_account",
            ),
        ),
    ),
    Checker(
        "crossed-variance-checker",
        "Pollenomics.Commands.Statistics.CrossedVariance",
        "BIJUX_LRA_CROSSED_VARIANCE_CHECKER",
        (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.test_author_site_crossed_variance",
                "test_crossed_compiled_reader_rejects_altered_moment",
            ),
        ),
    ),
    Checker(
        "count-checker",
        "Pollenomics.Commands.Data.Count",
        "BIJUX_LRA_COUNT_CHECKER",
        (
            (
                "packages.bijux-pollenomics-lra.tests.regression.workflows.test_checked_love_counts",
                "test_exact_counts_shadow_actual_analytical_love",
            ),
        ),
    ),
    Checker(
        "pairing-checker",
        "Pollenomics.Commands.Data.Pairing",
        "BIJUX_LRA_PAIRING_CHECKER",
        (
            (
                "packages.bijux-pollenomics-lra.tests.regression.workflows.test_checked_series_pairing",
                "test_lean_shadow_checker_for_real_series",
            ),
            (
                "packages.bijux-pollenomics.tests.unit.analysis.lra_validation.evaluation.observation_sources.test_sources",
                "test_checked_native_row_ownership_at_public_reader",
            ),
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_counting_coverage",
                "test_checked_draw_pairing_at_counting_review",
            ),
        ),
    ),
)

CHECKER_ENV = {item.env: item.binary for item in CHECKERS}
REQUIRED_CHECKER_TESTS = tuple(
    dict.fromkeys(test for item in CHECKERS for test in item.tests)
)
REQUIRED_CONSUMER_TESTS = (
    (
        "packages.bijux-pollenomics.tests.unit.analysis.fieldwork.land_use.test_retained_proxy_directions",
        "test_published_proxy_export_replays_pinned_source",
    ),
    (
        "packages.bijux-pollenomics-dev.tests.lra_validation.joint_age_scenarios.test_source",
        "test_finite_checker_boundaries_and_unshared_middle",
    ),
    (
        "packages.bijux-pollenomics-dev.tests.lra_validation.joint_age_scenarios.test_source",
        "test_synthetic_source_joint_scenarios_with_compiled_checker",
    ),
    (
        "packages.bijux-pollenomics-dev.tests.landscape_history.landclim.test_cancellation_attribution",
        "test_retained_cohort_has_one_exact_weight_and_taxon_scale",
    ),
    (
        "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_site_support",
        "test_retained_site_gap_and_claim_credit",
    ),
    (
        "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_site_support",
        "test_claim_identity_is_preserved_for_conditional_screens",
    ),
    (
        "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_site_support",
        "test_equal_size_site_inventory_cannot_hide_a_substituted_owner",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.neotoma.acquisition.client.test_download_scheduling",
        "test_successful_batch_preserves_sorted_exact_coverage",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.neotoma.acquisition.client.test_download_scheduling",
        "test_serial_failure_does_not_submit_later_work",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.neotoma.acquisition.client.test_download_scheduling",
        "test_inflight_requests_finish_without_starting_later_work",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.neotoma.acquisition.client.test_download_scheduling",
        "test_inflight_failures_report_smallest_admitted_dataset",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.neotoma.acquisition.client.test_download_scheduling",
        "test_coverage_refusal_stops_serial_batch",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.neotoma.acquisition.client.test_download_scheduling",
        "test_finished_failure_stops_refill_before_other_completion_is_consumed",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.acquisition.full.test_retry_budget_transport",
        "test_context_transport_certificate_refusal_preserves_actual_receipt",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.acquisition.full.test_retry_budget_transport",
        "test_source_retry_budget_counts_actual_requests_and_backpressure",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.acquisition.full.test_retry_budget_transport",
        "test_source_retry_after_and_success_are_not_hidden",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.acquisition.full.test_retry_budget_transport",
        "test_full_acquisition_receipt_counts_actual_attempts",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.acquisition.full.test_retry_budget_transport",
        "test_certificate_fallback_requires_opt_in_and_uses_outer_budget",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.acquisition.full.test_retry_budget_transport",
        "test_public_collection_retries_only_the_declared_actual_requests",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.acquisition.full.test_retry_budget_transport",
        "test_full_acquisition_explicit_tls_exception_is_budgeted",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.acquisition.full.test_retry_budget_transport",
        "test_exact_range_eof_does_not_retry_http_refusal",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.acquisition.full.test_retry_budget_transport",
        "test_retry_after_cap_for_rate_limit_and_service_refusal",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.acquisition.full.test_retry_budget_transport",
        "test_one_shot_transport_rejects_invalid_attempt_budgets",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.acquisition.full.test_retry_budget_transport",
        "test_injected_callback_without_insecure_keyword_fails_closed",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.test_identity_resolution",
        "test_exact_duplicate_preserves_source_identity_and_admission[ambiguous]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.test_identity_resolution",
        "test_exact_duplicate_preserves_source_identity_and_admission[provisional]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.test_identity_resolution",
        "test_exact_duplicate_preserves_source_identity_and_admission[final]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.test_identity_resolution",
        "test_unresolved_identity_survives_final_row_permutation_and_regrouping",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.test_identity_resolution",
        "test_provisional_obligation_survives_compatible_final_row",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.test_identity_resolution",
        "test_compatible_final_sources_remain_final_and_conflicts_refuse",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.test_identity_resolution",
        "test_unknown_identity_status_remains_unadmitted_and_notes_are_preserved",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.test_identity_resolution",
        "test_mixed_admission_evidence_cannot_be_promoted_by_source_order",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.test_identity_resolution",
        "test_distinct_recovered_evidence_can_remain_final_in_either_order",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.test_identity_resolution",
        "test_sample_merger_and_normalizer_share_recovered_evidence_policy",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.test_identity_resolution",
        "test_distinct_ambiguity_notes_survive_permutations_and_regrouping",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.test_identity_resolution",
        "test_literal_note_delimiters_are_preserved_as_source_text",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.test_identity_resolution_retained",
        "test_retained_ambiguous_rows_do_not_gain_normalized_admission",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.recovery.test_archive_ownership",
        "test_ncbi_fallback_remains_experiment_only_and_unverified",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.recovery.test_archive_ownership",
        "test_public_master_requires_rectangular_project_owned_rows",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.recovery.test_archive_ownership",
        "test_filename_owner_sets_refuse_conflicts_in_both_orders",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.recovery.test_archive_ownership",
        "test_public_horse_builder_refuses_conflicting_archive_owners",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.recovery.test_coordinate_claims",
        "test_public_consumer_withholds_conflicting_coordinate_claims",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.recovery.test_coordinate_claims",
        "test_source_complete_pair_is_required_and_compatible",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.recovery.test_coordinate_claims",
        "test_withheld_claims_cannot_be_promoted_by_regrouping",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.recovery.test_coordinate_claims",
        "test_literal_withholding_marker_is_preserved_and_refuses",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.recovery.test_coordinate_claims",
        "test_coordinate_conflict_preserves_identity_and_evidence_obligations",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.evidence.test_palmyra_calendar",
        "test_palmyra_article_dates_use_both_calendar_endpoints",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.evidence.test_palmyra_calendar",
        "test_palmyra_bridge_retains_two_treatments_and_source_calendar",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.evidence.test_palmyra_calendar",
        "test_palmyra_article_wording_matches_retained_blob",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.evidence.test_palmyra_calendar",
        "test_palmyra_provenance_distinguishes_calendar_and_context",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.evidence.test_palmyra_calendar",
        "test_normalized_camel_samples_preserve_source_calendar_without_widening_roster",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.adna.test_animal_foundation_outputs.test_readiness_boundaries",
        "test_readiness_uses_exact_coverage_and_applicable_blockers",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.analysis.lra.source_cases.test_cover_contract",
        "test_public_source_case_regional_coverage_regression",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.analysis.lra.source_cases.test_cover_contract",
        "test_retained_v1_rehashed_regional_and_coverage_refusals",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.analysis.lra.inputs.test_point_age_request",
        "test_native_point_membership_uses_canonical_decimal_bin_boundary",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.analysis.lra.inputs.test_point_age_request",
        "test_native_point_reader_preserves_numeric_tokens_and_refuses_duplicate_keys",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.analysis.lra.inputs.test_point_age_request",
        "test_native_point_reader_refuses_dataset_id_hidden_by_float_rounding",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.analysis.lra.inputs.test_point_age_request",
        "test_native_point_reader_refuses_identity_collisions_and_extreme_exponents",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.analysis.lra.inputs.test_point_age_request",
        "test_native_point_window_refuses_omitted_adjacent_owner",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.analysis.lra.inputs.test_point_age_request",
        "test_native_decimal_upper_edge_and_unrepresentable_values_refuse_safely",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.analysis.lra.inputs.test_point_age_request",
        "test_native_point_window_uses_exact_decimal_membership",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.catalog.site_inventory.test_open_relative_period",
        "test_partial_calendar_bounds_survive_public_source_population",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.catalog.site_inventory.test_partial_relative_period",
        "test_only_source_supported_or_consistent_encoded_intervals_survive",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.catalog.site_inventory.test_partial_relative_period",
        "test_source_free_cache_preserves_legacy_point_and_keeps_encoded_label",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.catalog.site_inventory.test_partial_relative_period",
        "test_source_free_single_cached_bound_is_not_copied",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.catalog.site_inventory.test_partial_relative_period_retained",
        "test_retained_partial_periods_keep_site_and_claim_ownership",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.map_document.browser_semantics.chronology.test_generic_temporal_identity",
        "test_partial_sead_period_stays_contextual_in_display_and_time_filter",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.map_playback.test_source_chronology",
        "test_duplicate_source_level_refused_before_selecting_build[True]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.map_playback.test_source_chronology",
        "test_duplicate_source_level_refused_before_selecting_build[False]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.map_playback.test_source_chronology",
        "test_exact_taxon_feature_identity_must_match_selector[source_taxon_id]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.map_playback.test_source_chronology",
        "test_exact_taxa_can_share_literal_names_when_ids_differ",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.map_playback.test_source_chronology",
        "test_density_refuses_a_missing_interior_feature_contribution[0]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.map_playback.test_source_chronology",
        "test_density_refuses_a_missing_interior_feature_contribution[1]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.map_playback.test_source_chronology",
        "test_density_refuses_a_missing_interior_feature_contribution[2]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.map_playback.test_source_chronology",
        "test_density_preserves_closed_edges_and_temporal_gaps[100-100-2]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.map_playback.test_source_chronology",
        "test_density_preserves_closed_edges_and_temporal_gaps[40-160-0]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.source_chronology.test_validation",
        "test_projection_rejects_derived_receipt_tampering[eligible_observation_denominator]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.source_chronology.test_validation",
        "test_refusal_only_projection_has_a_valid_receipt",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.source_chronology.test_charcoal",
        "test_charcoal_selected_model_must_match_retained_native_reference[payload0-True]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.source_chronology.test_charcoal",
        "test_charcoal_selected_model_must_match_retained_native_reference[payload2-False]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.map_document.browser_semantics.chronology.test_generic_temporal_identity",
        "test_browser_refuses_flat_dates_that_contradict_declared_support[matching-interval]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.map_document.browser_semantics.chronology.test_generic_temporal_identity",
        "test_browser_refuses_flat_dates_that_contradict_declared_support[contradictory-interval]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.map_document.browser_semantics.chronology.test_generic_temporal_identity",
        "test_browser_refuses_flat_dates_that_contradict_declared_support[contradictory-point]",
    ),
    (
        "packages.bijux-pollenomics-dev.tests.lra_validation.test_neotoma_first_observed",
        "test_retained_betula_inventory_rejects_mutated_units_and_foreign_owner",
    ),
    (
        "packages.bijux-pollenomics-dev.tests.lra_validation.test_neotoma_first_observed",
        "test_named_export_custody_preserves_refusals_without_event_promotion",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.neotoma.workflow.test_review_population_accounting",
        "test_review_population_is_exhaustive_and_counts_distinguish_unavailable",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.neotoma.workflow.test_review_population_accounting",
        "test_review_renderer_retains_legacy_v4_and_v5_contracts",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.intake.test_worksheet_identity",
        "test_absolute_and_relative_worksheet_targets_match_across_entry_points",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.intake.test_worksheet_identity",
        "test_landclim_quality_refuses_duplicate_cell_in_either_order[False]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.intake.test_worksheet_identity",
        "test_landclim_quality_refuses_cell_address_from_another_row[False]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.analysis.propagation.candidates.test_exact_lag_threshold",
        "test_represented_lag_compares_before_rounded_subtraction",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.analysis.propagation.network.test_duplicate_numeric_identity",
        "test_equal_numeric_duplicate_representative_is_order_independent",
    ),
    (
        "packages.bijux-pollenomics-lra.tests.unit.workflows.test_series_coordinate_seed",
        "test_positional_final_stage_collision_refuses_before_any_child",
    ),
    (
        "packages.bijux-pollenomics-lra.tests.unit.workflows.test_series_coordinate_seed",
        "test_positional_collision_free_seed_replays_without_changing_historical_streams",
    ),
    (
        "packages.bijux-pollenomics-lra.tests.unit.workflows.test_single_site_delta_publication",
        "test_narrow_peatland_uses_resolved_survival_difference",
    ),
    (
        "packages.bijux-pollenomics-lra.tests.unit.workflows.test_single_site_delta_publication",
        "test_ordinary_peatland_and_unresolved_scale",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.catalog.site_inventory.test_compound_periods",
        "test_compound_period_claims_remain_single_and_unresolved_in_consumers",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.catalog.site_inventory.test_compound_periods",
        "test_retained_compound_period_records_remain_indivisible",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.analysis.fieldwork.land_use.test_distance_precision",
        "test_fieldwork_context_uses_unrounded_coordinates_at_radius_boundary",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.analysis.fieldwork.evidence_richness.test_human_sample_accounting",
        "test_human_locality_sample_accounting_in_public_report",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.analysis.fieldwork.test_ranking_sensitivity",
        "test_namespaced_tokens_stay_distinct_in_every_profile",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.analysis.fieldwork.test_ranking_sensitivity",
        "test_shared_anchor_refuses_incompatible_coordinates",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.analysis.fieldwork.test_ranking_sensitivity",
        "test_shared_anchor_uses_a_complete_source_coordinate_pair",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.analysis.fieldwork.test_ranking_sensitivity",
        "test_partial_coordinate_rows_do_not_invent_a_complete_anchor",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.analysis.fieldwork.test_ranking_sensitivity",
        "test_tokenless_fallback_anchors_remain_distinct_in_sensitivity",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.adna.public_outputs.test_chronology_assignment_confidence",
        "test_comparison_confidence_is_independent_of_locality_order",
    ),
    (
        "packages.bijux-pollenomics-lra.tests.unit.workflows.test_forward",
        "test_forward_validates_thin_annulus_relative_to_physical_area",
    ),
    (
        "packages.bijux-pollenomics-lra.tests.unit.workflows.test_forward",
        "test_forward_refuses_shore_offset_rounded_to_boundary",
    ),
    (
        "packages.bijux-pollenomics-lra.tests.unit.dispersal.test_receiver_annulus",
        "test_disk_direct_coefficient_respects_radial_bounds",
    ),
    (
        "packages.bijux-pollenomics-lra.tests.unit.dispersal.test_receiver_annulus",
        "test_disk_refuses_unresolved_coefficient_scaling",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.analysis.lra_validation.test_spatial.test_support",
        "test_separation_encloses_represented_residual_in_both_orders",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.analysis.lra_validation.evaluation.test_scoring",
        "test_evaluator_refuses_buffer_above_represented_separation",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.species.homo_sapiens.test_location_conflicts",
        "test_public_release_refuses_conflicting_locations_before_country_filter",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.spatial.test_representative_geometry_admission",
        "test_multipolygon_ranks_net_planar_area_independent_of_winding[False]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.spatial.test_representative_geometry_admission",
        "test_multipolygon_ranks_net_planar_area_independent_of_winding[True]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.raa.test_density_accounting",
        "test_malformed_line_branch_cannot_contribute_density",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.neotoma.country.test_site_geometry",
        "test_out_of_range_vertex_cannot_be_hidden_by_polygon_center[90.00000000000000001]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.neotoma.country.test_site_geometry",
        "test_pole_boundary_and_extra_ordinates_remain_admissible",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.spatial.country_classification.test_topology_ownership",
        "test_open_and_closed_country_rings_use_same_boundary[point0]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.spatial.country_classification.test_topology_ownership",
        "test_mutating_returned_rings_cannot_mutate_cache_but_source_edit_invalidates",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.svar.test_capture",
        "test_one_inconsistent_ring_refuses_the_entire_page",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.svar.test_capture",
        "test_page_accepts_matching_or_omitted_position_count",
    ),
    (
        "packages.bijux-pollenomics-lra.tests.unit.reconstruction.test_reveals_column_identity",
        "test_generated_output_collision_refuses_before_reveals[A.mean]",
    ),
    (
        "packages.bijux-pollenomics-lra.tests.unit.reconstruction.test_reveals_column_identity",
        "test_valid_coordinate_survives_public_write_without_duplicate_columns",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.species.homo_sapiens.materialization.test_header_identity",
        "test_selected_columns_are_unambiguous_in_both_consumers",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.sources.archive.ena.test_fastq_inventory_positions",
        "test_required_fastq_inventory_keeps_positions_and_missingness",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.sources.test_archive_accession_families",
        "test_retained_experiments_and_runs_preserve_archive_family",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.sources.test_archive_accession_families",
        "test_reserved_archive_tokens_do_not_become_genbank_ranges",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.tables.test_horse_coordinate_axis",
        "test_retained_ginnerup_exception_binds_source_row_and_literal",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.landclim.data.test_coordinate_normalization",
        "test_retained_marquer_longitude_refuses_mutated_minutes",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.aadr.test_json_identity",
        "test_required_json_admission_refuses_ambiguous_and_nonfinite",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.sources.archive.ena.test_selector_ownership",
        "test_required_native_selector_ownership_and_extra_override",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.workflow.adna_normalization.test_source_bound_locality_view",
        "test_real_sample_builder_and_locality_consumer_share_source_policy",
    ),
    (
        "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.test_reveals_direction_resolution",
        "test_guard_refuses_unrounded_extreme_ratio_tie",
    ),
    (
        "packages.bijux-pollenomics-dev.tests.lra_validation.test_deepest_pollen",
        "test_native_source_inventory_matches_readiness",
    ),
    (
        "packages.bijux-pollenomics-dev.tests.ci.formal.test_bokesjon_certificate",
        "test_issued_receipt_refuses_stale_inputs_and_ignores_unrelated_changes",
    ),
    (
        "packages.bijux-pollenomics-dev.tests.source_completion.test_swedish_training_leverage",
        "test_retained_three_folds_replay_actual_fits",
    ),
    (
        "packages.bijux-pollenomics-dev.tests.source_completion.test_swedish_training_leverage",
        "test_symmetric_midpoint_and_signed_extrapolation",
    ),
    *REQUIRED_CHECKER_TESTS,
    (
        "packages.bijux-pollenomics-lra.tests.unit.provenance.test_extended_scalar_identity",
        "test_hosted_linux_wide_longdouble_identity",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.workflow.adna_normalization.test_normalized_evidence.AdnaNormalizationUnitTests",
        "test_normalized_animal_samples_are_final_non_pollen_evidence",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.workflow.adna_normalization.test_species_bundle_contract.AdnaNormalizationUnitTests",
        "test_species_normalization_bundle_builds_project_and_study_summaries_for_horse",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.adna.projects.evidence.chronology.test_elapsed_age_evidence",
        "test_complete_date_tokens_and_censored_claims_preserve_evidence",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.analysis.lra_validation.evaluation.observation_access.test_access",
        "test_review_calendar_day_must_not_follow_utc_access_start",
    ),
    (
        "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.test_english_distance_order",
        "test_retained_receiver_order",
    ),
    (
        "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.test_english_distance_order",
        "test_rehashed_gap_in_retained_geometry_is_refused",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.evidence.test_partial_period_reconciliation",
        "test_partial_period_changes_only_derived_values_without_mutation",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.evidence.test_partial_period_reconciliation",
        "test_public_builder_refuses_unadmitted_source",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.evidence.test_partial_period_reconciliation",
        "test_public_builder_binds_lineage_cache_admission_and_source_tables",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.evidence.test_partial_period_reconciliation_retained",
        "test_retained_source_reconciliation_preserves_eleven_sole_label_sites",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.neotoma.chronology.test_quality",
        "test_owned_reversal_survives_foreign_dataset_claim",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.neotoma.chronology.test_quality",
        "test_owned_competing_claims_withhold_point_order",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.neotoma.chronology.test_quality",
        "test_missing_source_point_withholds_order_instead_of_skipping_sample",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.neotoma.chronology.test_quality",
        "test_control_conflict_without_alternative_withholds_envelope",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.neotoma.chronology.test_quality",
        "test_malformed_control_conflict_detail_withholds_envelope",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.adna.public_outputs.test_country_scope_counts",
        "test_sample_counts_do_not_cross_species_scope_or_country",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.adna.public_outputs.test_country_scope_counts",
        "test_one_scope_keeps_its_sample_total",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.adna.public_outputs.test_chronology_interval_boundaries",
        "test_public_comparisons_require_endpoints_and_include_contact[mean-only]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.adna.public_outputs.test_chronology_interval_boundaries",
        "test_public_comparisons_require_endpoints_and_include_contact[partial]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.adna.public_outputs.test_chronology_interval_boundaries",
        "test_public_comparisons_require_endpoints_and_include_contact[explicit-point]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.adna.public_outputs.test_chronology_interval_boundaries",
        "test_public_comparisons_require_endpoints_and_include_contact[endpoint-contact]",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.adna.public_outputs.test_chronology_interval_boundaries",
        "test_first_signal_accounts_for_reversed_and_undated_rows",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.adna.public_outputs.test_country_scope_counts",
        "test_unmatched_sample_and_duplicate_species_scopes_are_refused",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.adna.public_outputs.test_country_scope_counts",
        "test_country_payload_supplies_missing_row_country",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.reporting.adna.public_outputs.test_country_scope_counts",
        "test_missing_evidence_is_not_counted_and_invalid_identity_is_refused",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.acquisition.full.test_source_json_admission",
        "test_initial_source_bytes_refuse_ambiguous_or_nonfinite_json",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.acquisition.full.test_source_json_admission",
        "test_linked_source_bytes_refuse_ambiguous_owner_before_join",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.acquisition.full.test_source_json_admission",
        "test_valid_source_bytes_preserve_rows_and_page_completion",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.acquisition.full.test_source_json_admission",
        "test_later_ambiguous_page_retains_partial_failure_and_request_context",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.acquisition.full.test_source_json_admission",
        "test_valid_linked_source_page_reaches_inventory_without_new_identity",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.acquisition.full.test_source_json_admission",
        "test_injected_decoded_nonfinite_source_cannot_complete_a_receipt",
    ),
    (
        "packages.bijux-pollenomics.tests.unit.collection.sources.sead.acquisition.full.test_source_json_admission",
        "test_injected_decoded_nonfinite_linked_value_cannot_join",
    ),
)


def validate_checker_ownership(
    root: Path, checkers: tuple[Checker, ...], consumer_args: tuple[str, ...]
) -> None:
    """Require every declared checker to have selected, named consumers."""
    lake = tomllib.loads((root / "formal/lakefile.toml").read_text())
    targets = [entry["name"] for entry in lake["lean_exe"]]
    roots = {entry["name"]: entry["root"] for entry in lake["lean_exe"]}
    binaries = [item.binary for item in checkers]
    environments = [item.env for item in checkers]
    if (
        len(targets) != len(set(targets))
        or len(binaries) != len(set(binaries))
        or len(environments) != len(set(environments))
        or set(targets) != set(binaries)
        or any(roots.get(item.binary) != item.module for item in checkers)
        or not set(targets).issubset(lake["defaultTargets"])
        or any(not item.env.startswith("BIJUX_LRA_") for item in checkers)
    ):
        raise ValueError("Formal checker ownership differs from Lake targets")
    ownership = [(test, item.binary) for item in checkers for test in item.tests]
    if len(ownership) != len(set(ownership)) or any(
        not item.tests for item in checkers
    ):
        raise ValueError("Formal checker consumer ownership is incomplete or duplicate")
    for item in checkers:
        for module, name in item.tests:
            path = module.replace(".", "/") + ".py"
            selected = any(
                arg == path or arg == f"{path}::{name}" for arg in consumer_args
            )
            source = root / path
            if not selected or not source.is_file() or source.is_symlink():
                raise ValueError(
                    f"Formal checker consumer is not selected: {module}::{name}"
                )
            tree = ast.parse(source.read_text())
            matches = [
                node
                for node in tree.body
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name == name
            ]
            if len(matches) != 1 or not any(
                isinstance(node, ast.Constant) and node.value == item.env
                for node in ast.walk(matches[0])
            ):
                raise ValueError(
                    f"Formal checker consumer is missing: {module}::{name}"
                )


def validate_audits(formal: Path, audits: tuple[Audit, ...]) -> None:
    """Refuse missing, duplicate or mismatched named audit execution entries."""
    paths = [item.path for item in audits]
    logs = [item.log for item in audits]
    actual = {
        p.relative_to(formal).as_posix()
        for p in (formal / "Tests").rglob("*Audit.lean")
    }
    if (
        len(paths) != len(set(paths))
        or len(logs) != len(set(logs))
        or set(paths) != actual
    ):
        raise ValueError("Formal audit registry differs from authored audit files")
    for item in audits:
        declarations = re.findall(
            r"^#print axioms\s+(\S+)\s*$",
            (formal / item.path).read_text(),
            re.MULTILINE,
        )
        if declarations != [item.theorem]:
            raise ValueError(f"Formal audit theorem differs: {item.path}")


def validate_build_sources(formal: Path, build: Path) -> None:
    """Reject stale, missing or extra proof source files in the build root."""

    def sources(root: Path) -> dict[str, bytes]:
        domains = (root / "Pollenomics", root / "Tests")
        if any(p.is_symlink() or not p.is_dir() for p in domains):
            raise ValueError("Formal source contains a missing or linked domain")
        paths = list(root.glob("*.lean"))
        for domain in domains:
            paths.extend(domain.rglob("*.lean"))
        paths.extend(
            root / name
            for name in ("lean-toolchain", "lakefile.toml", "lake-manifest.json")
        )
        if any(not p.is_file() or p.is_symlink() for p in paths):
            raise ValueError("Formal source contains a missing or linked file")
        return {p.relative_to(root).as_posix(): p.read_bytes() for p in paths}

    if sources(formal) != sources(build):
        raise ValueError("Formal build source differs from current source")


def validate_module_reachability(build: Path) -> None:
    """Require each authored library module to belong to a default build root."""
    lake = tomllib.loads((build / "lakefile.toml").read_text())
    defaults = lake["defaultTargets"]
    if "Pollenomics" not in defaults:
        raise ValueError("Formal library must be a default build target")
    executables = lake["lean_exe"]
    if any(item["name"] not in defaults for item in executables):
        raise ValueError("Formal checker must be a default build target")
    expected = {Path("Pollenomics.lean")}
    expected.update(
        path.relative_to(build) for path in (build / "Pollenomics").rglob("*.lean")
    )
    pending = [Path("Pollenomics.lean")]
    pending.extend(
        Path(item["root"].replace(".", "/") + ".lean") for item in executables
    )
    reached: set[Path] = set()
    lib = (build / ".lake/build/lib/lean").resolve()
    while pending:
        source = pending.pop()
        if source in reached:
            continue
        if source not in expected:
            raise ValueError(f"Formal build root has no owned source: {source}")
        if not (lib / source.with_suffix(".olean")).is_file():
            raise ValueError(f"Formal module object is missing: {source}")
        reached.add(source)
        result = subprocess.run(
            ["lake", "env", "lean", "--deps", source.as_posix()],
            cwd=build,
            check=True,
            capture_output=True,
            text=True,
        )
        for line in result.stdout.splitlines():
            dependency = Path(line)
            if not dependency.is_absolute():
                raise ValueError("Invalid Lean dependency output")
            dependency = dependency.resolve()
            if dependency.is_relative_to(lib) and dependency.suffix == ".olean":
                if not dependency.is_file():
                    raise ValueError(
                        f"Formal dependency object is missing: {dependency}"
                    )
                relative = dependency.relative_to(lib).with_suffix(".lean")
                if relative.parts[0] == "Pollenomics" or relative == Path(
                    "Pollenomics.lean"
                ):
                    if relative not in expected:
                        raise ValueError(
                            f"Formal import has no owned source: {relative}"
                        )
                    pending.append(relative)
    if expected != reached:
        missing = ", ".join(sorted(path.as_posix() for path in expected - reached))
        raise ValueError(f"Formal modules are outside default build roots: {missing}")


def _digest_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _tree_digest(root: Path) -> str:
    if not root.is_dir() or root.is_symlink():
        raise ValueError("Formal build receipt requires a real build tree")
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("Formal build tree contains a link")
        if path.is_file():
            name = path.relative_to(root).as_posix().encode()
            digest.update(len(name).to_bytes(8, "big"))
            digest.update(name)
            digest.update(bytes.fromhex(_digest_file(path)))
    return digest.hexdigest()


def _shared_runtime_name() -> str:
    name = {"linux": "libleanshared.so", "darwin": "libleanshared.dylib"}.get(
        sys.platform
    )
    if name is None:
        raise ValueError("Formal checker runtime is unsupported on this platform")
    return name


def toolchain_identity(build: Path) -> dict[str, object]:
    """Identify the tools Lake selects in the pinned workspace, including proxies."""
    if (build / "lean-toolchain").read_text().strip() != PIN:
        raise ValueError("Lean toolchain pin differs")
    probe = (
        "import json, os, shutil; "
        "print(json.dumps({'sysroot': os.environ.get('LEAN_SYSROOT'), "
        "'executables': {n: shutil.which(n) for n in "
        "('lean', 'lake', 'leanchecker')}}))"
    )
    selected = json.loads(
        subprocess.run(
            ["lake", "env", sys.executable, "-c", probe],
            cwd=build,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    )
    root = Path(selected["sysroot"]).resolve()
    executables = {}
    for name, value in selected["executables"].items():
        if value is None:
            raise FileNotFoundError(f"Missing toolchain executable: {name}")
        executable = Path(value).resolve()
        if executable != root / "bin" / name or not executable.is_file():
            raise ValueError(f"Unexpected toolchain executable: {name}")
        executables[name] = {
            "path": str(executable),
            "sha256": _digest_file(executable),
        }
    version = subprocess.run(
        ["lake", "env", "lean", "--version"],
        cwd=build,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    if not version.startswith("Lean (version 4.28.0,"):
        raise ValueError("Lean executable does not match the pinned version")
    runtime = root / "lib/lean" / _shared_runtime_name()
    if runtime.is_symlink() or not runtime.is_file() or runtime.stat().st_nlink != 1:
        raise ValueError("Lean shared runtime is missing or linked")
    return {
        "version": version,
        "executables": executables,
        "shared_runtime": {"path": str(runtime), "sha256": _digest_file(runtime)},
    }


def _install_shared_runtime(build: Path, toolchain: dict[str, object]) -> None:
    """Copy the selected runtime into the receipt-bound checker workspace."""
    selected = toolchain.get("shared_runtime")
    if type(selected) is not dict or set(selected) != {"path", "sha256"}:
        raise ValueError("Lean shared runtime identity is invalid")
    source = Path(selected["path"])
    if (
        source.is_symlink()
        or not source.is_file()
        or source.stat().st_nlink != 1
        or _digest_file(source) != selected["sha256"]
    ):
        raise ValueError("Lean shared runtime changed before installation")
    _validate_lake_tree(build)
    destination = build / ".lake/build/lib/lean" / _shared_runtime_name()
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    if _digest_file(destination) != selected["sha256"]:
        raise ValueError("Lean shared runtime copy differs from the toolchain")


def restore_transferred_runtime(
    formal: Path, build: Path, audit_manifest: Path | None = None
) -> None:
    """Reconstruct the omitted runtime, then validate the complete transfer."""
    receipt = _receipt_path(build, ".formal-gate-build.json")
    try:
        original = json.loads(receipt.read_text())
    except (OSError, ValueError) as error:
        raise ValueError("Transferred build receipt is missing or invalid") from error
    selected = toolchain_identity(build)
    if type(original) is not dict or original.get("toolchain") != selected:
        raise ValueError(
            "Transferred build toolchain differs from the selected toolchain"
        )
    _validate_lake_tree(build)
    runtime = build / ".lake/build/lib/lean" / _shared_runtime_name()
    if runtime.is_symlink() or runtime.exists():
        raise ValueError("Transferred bundle must omit the shared runtime")
    _install_shared_runtime(build, selected)
    if audit_manifest is None:
        validate_build_receipt(formal, build)
    else:
        from .audit_bundle import _run_identity, validate_subset

        if audit_manifest.is_symlink() or not audit_manifest.is_file():
            raise ValueError("Transferred audit manifest must be a regular file")
        manifest = audit_manifest.read_bytes()
        head, run = _run_identity()
        validate_subset(formal, build, manifest, head=head, run=run)
        if audit_manifest.read_bytes() != manifest:
            raise ValueError("Transferred audit manifest changed")


def _validate_lake_tree(build: Path) -> None:
    """Refuse linked or special Lake-owned paths before invoking Lake."""
    lake = build / ".lake"
    if lake.is_symlink() or (lake.exists() and not lake.is_dir()):
        raise ValueError("Formal Lake tree contains a link or invalid entry")
    if not lake.exists():
        return
    for item in lake.rglob("*"):
        if item.is_symlink() or not (item.is_file() or item.is_dir()):
            raise ValueError("Formal Lake tree contains a link or invalid entry")
        if item.is_file() and item.stat().st_nlink != 1:
            raise ValueError("Formal Lake tree contains a hard link")


def _receipt(formal: Path, build: Path) -> dict[str, object]:
    validate_build_sources(formal, build)
    _validate_lake_tree(build)
    return {
        "source": _tree_digest(formal / "Pollenomics"),
        "audits": _tree_digest(formal / "Tests"),
        "build": _tree_digest(build / ".lake/build"),
        "toolchain": toolchain_identity(build),
        "runner": _digest_file(Path(__file__)),
        "axiom_policy": _digest_file(Path(__file__).with_name("axioms.py")),
        "dependency_policy": _digest_file(
            Path(__file__).with_name("dependency_graph.py")
        ),
        "validator_test": _digest_file(
            ROOT / "packages/bijux-pollenomics-dev/tests/ci/formal/test_axioms.py"
        ),
        "lakefile": _digest_file(formal / "lakefile.toml"),
        "manifest": _digest_file(formal / "lake-manifest.json"),
        "pin": _digest_file(formal / "lean-toolchain"),
        "entry": _digest_file(formal / "Pollenomics.lean"),
    }


def _receipt_path(build: Path, name: str) -> Path:
    receipt = build / name
    if receipt.is_symlink() or (
        receipt.exists() and (not receipt.is_file() or receipt.stat().st_nlink != 1)
    ):
        raise ValueError("Formal gate receipt cannot be linked or invalid")
    return receipt


def invalidate_audit_receipt(build: Path) -> None:
    """Mark the audit as incomplete before executing it."""
    _receipt_path(build, ".formal-gate-audits.json").write_text(
        '{"status":"running"}', encoding="utf-8"
    )


def run_audit_stage(
    build: Path, *, receipt_validator: Callable[[Path, Path], None] | None = None
) -> None:
    """Invalidate earlier success, test the validator, then run all audits."""
    invalidate_audit_receipt(build)
    if receipt_validator is None:
        run_lint(ROOT / "formal", build, False)
    else:
        run_lint(ROOT / "formal", build, False, receipt_validator=receipt_validator)
    run_axiom_stage(build, receipt_validator=receipt_validator)


def run_axiom_stage(
    build: Path,
    *,
    receipt_validator: Callable[[Path, Path], None] | None = None,
    candidate: bool = False,
    shard: int | None = None,
) -> None:
    """Check the validator and named axioms before recording their result."""
    invalidate_audit_receipt(build)
    if shard is not None and not candidate:
        raise ValueError("A partial axiom audit cannot publish a complete receipt")
    if candidate:
        _receipt_path(build, ".formal-gate-axioms.json").write_text(
            '{"status":"running"}', encoding="utf-8"
        )
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "packages/bijux-pollenomics-dev/tests/ci/formal/test_axioms.py"),
        ],
        check=True,
    )
    if candidate:
        run_audits(
            ROOT / "formal",
            build,
            receipt_validator=receipt_validator,
            candidate=True,
            shard=shard,
        )
    elif receipt_validator is None:
        run_audits(ROOT / "formal", build)
    else:
        run_audits(ROOT / "formal", build, receipt_validator=receipt_validator)


def validate_lean_style(sources: tuple[Path, ...]) -> None:
    """Reject whitespace that obscures the governed Lean sources."""
    for source in sources:
        content = source.read_bytes()
        if (
            not content.endswith(b"\n")
            or b"\r" in content
            or any(
                b"\t" in line[: len(line) - len(line.lstrip(b" \t"))]
                or line.rstrip(b" \t") != line
                for line in content.splitlines()
            )
        ):
            raise ValueError(f"Lean source whitespace is invalid: {source}")


def _run_lean_batch(
    build: Path,
    sources: tuple[str, ...],
    flags: tuple[str, ...],
    consume: Callable[[str, subprocess.CompletedProcess[str]], None],
) -> None:
    """Run independent read-only Lean commands with a bounded process count."""

    def elaborate(source: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["lake", "env", "lean", *flags, source],
            cwd=build,
            capture_output=True,
            text=True,
            check=True,
        )

    # Keep only one bounded window in flight. A failed later command must not
    # permit additional work to start while an earlier command is still running.
    # Running subprocesses are allowed to finish before the executor exits.
    with ThreadPoolExecutor(max_workers=LEAN_BATCH_WORKERS) as executor:
        for offset in range(0, len(sources), LEAN_BATCH_WORKERS):
            selected = sources[offset : offset + LEAN_BATCH_WORKERS]
            futures = [executor.submit(elaborate, source) for source in selected]
            try:
                done, _pending = wait(futures, return_when=FIRST_EXCEPTION)
                for future in futures:
                    if future in done and future.exception() is not None:
                        future.result()
                for source, future in zip(selected, futures, strict=True):
                    consume(source, future.result())
            except BaseException as error:
                for future in futures:
                    future.cancel()
                if isinstance(error, subprocess.CalledProcessError):
                    if error.stdout:
                        print(error.stdout, end="", flush=True)
                    if error.stderr:
                        print(error.stderr, file=sys.stderr, end="", flush=True)
                raise


def validate_proof_imports(build: Path, sources: tuple[Path, ...]) -> None:
    """Reject transitive owned proof dependencies on command entry points."""
    selected = tuple(
        source.relative_to(build).as_posix()
        for source in sources
        if source.relative_to(build).parts[0] != "Tests"
        and not dependency_graph.is_command_source(source.relative_to(build).as_posix())
    )
    proof_sources = set(selected)
    graph: dict[str, list[str]] = {}

    def collect(source: str, result: subprocess.CompletedProcess[str]) -> None:
        graph[source] = dependency_graph.owned_dependencies(
            build, proof_sources, source, result.stdout
        )

    _run_lean_batch(build, selected, ("--deps",), collect)
    dependency_graph.validate_proof_graph(graph)


def run_lint(
    formal: Path,
    build: Path,
    include_audits: bool = True,
    *,
    receipt_validator: Callable[[Path, Path], None] | None = None,
    shard: int | None = None,
) -> None:
    """Strictly elaborate authored sources against the verified build."""
    validator = receipt_validator or validate_build_receipt
    validator(formal, build)
    sources = tuple(sorted(build.glob("*.lean"))) + tuple(
        sorted(
            path
            for domain in ("Pollenomics", "Tests")
            for path in (build / domain).rglob("*.lean")
        )
    )
    validate_lean_style(sources)
    validate_proof_imports(build, sources)
    with tempfile.TemporaryDirectory(prefix="lean-lint-control-", dir=build) as name:
        fixture = Path(name) / "unused-variable.lean"
        fixture.write_text("def ignored (unused : Nat) : Nat := 0\n")
        control = subprocess.run(
            ["lake", "env", "lean", *LEAN_STRICT_FLAGS, str(fixture)],
            cwd=build,
            capture_output=True,
            text=True,
            check=False,
        )
        if control.returncode == 0 or "unused variable" not in (
            control.stdout + control.stderr
        ):
            raise ValueError("Lean warning-as-error control did not fail as expected")
    audit_paths = {item.path for item in AUDITS}
    selected = tuple(
        source.relative_to(build).as_posix()
        for source in sources
        if include_audits or source.relative_to(build).as_posix() not in audit_paths
    )

    if shard is not None:
        if include_audits:
            raise ValueError(
                "Sharded source lint requires the named audits to be separate"
            )
        from .audit_shards import SHARD_COUNT, partition

        selected = partition(selected, shard, SHARD_COUNT)

    def emit(_source: str, result: subprocess.CompletedProcess[str]) -> None:
        print(result.stdout, end="", flush=True)
        if result.stderr:
            print(result.stderr, file=sys.stderr, end="", flush=True)

    _run_lean_batch(build, selected, LEAN_STRICT_FLAGS, emit)
    validator(formal, build)


def record_build_receipt(
    formal: Path, build: Path, *, expected_toolchain: dict[str, object] | None = None
) -> None:
    """Record the exact local build immediately after kernel rechecking."""
    receipt = _receipt_path(build, ".formal-gate-build.json")
    details = _receipt(formal, build)
    if expected_toolchain is not None and details["toolchain"] != expected_toolchain:
        raise ValueError("Lean toolchain changed before the build receipt")
    receipt.write_text(json.dumps(details, sort_keys=True), encoding="utf-8")


def validate_build_receipt(formal: Path, build: Path) -> None:
    """Require the current proof build to match its verified receipt."""
    receipt = _receipt_path(build, ".formal-gate-build.json")
    try:
        previous = json.loads(receipt.read_text())
    except (OSError, ValueError) as error:
        raise ValueError("Formal build receipt is missing or invalid") from error
    if previous != _receipt(formal, build):
        raise ValueError("Formal build receipt differs from current build")


def validate_audit_receipt(formal: Path, build: Path) -> None:
    """Require successful audits for the current verified build."""
    validate_build_receipt(formal, build)
    receipt = _receipt_path(build, ".formal-gate-audits.json")
    try:
        audit = json.loads(receipt.read_text())
    except (OSError, ValueError) as error:
        raise ValueError("Formal audit receipt is missing or invalid") from error
    if audit != {
        "build_receipt": _digest_file(build / ".formal-gate-build.json"),
        "status": "passed",
    }:
        raise ValueError("Formal audit receipt does not match the verified build")


def _owned_root(candidate: Path) -> Path:
    artifacts = ROOT / "artifacts"
    if artifacts.is_symlink() or candidate.is_symlink():
        raise ValueError("Formal gate root cannot be a symlink")
    root = candidate.resolve()
    if root.parent != artifacts.resolve() or not root.is_dir():
        raise ValueError("Formal gate root must be a direct artifact directory")
    marker = root / ".formal-gate-owned"
    if marker.is_symlink() or not marker.is_file() or marker.read_text() != str(ROOT):
        raise ValueError("Formal gate root lacks its ownership marker")
    return root


def _prepare(candidate: Path, *, exists: bool = False) -> Path:
    artifacts = ROOT / "artifacts"
    artifacts.mkdir(exist_ok=True)
    if (
        artifacts.is_symlink()
        or candidate.is_symlink()
        or candidate.resolve().parent != artifacts.resolve()
    ):
        raise ValueError("Formal gate root must be a direct artifact directory")
    if not exists:
        candidate.mkdir()
    elif any(candidate.iterdir()):
        raise ValueError("Formal gate root must start empty")
    shutil.copytree(
        ROOT / "formal",
        candidate,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(".lake"),
    )
    (candidate / ".formal-gate-owned").write_text(str(ROOT), encoding="utf-8")
    return _owned_root(candidate)


def run_build(build: Path) -> None:
    """Build and independently check the exact pinned proof workspace."""
    validate_build_sources(ROOT / "formal", build)
    if (build / "lean-toolchain").read_text().strip() != PIN:
        raise ValueError("Lean toolchain pin differs")
    _validate_lake_tree(build)
    for name in (".formal-gate-build.json", ".formal-gate-audits.json"):
        _receipt_path(build, name).write_text('{"status":"running"}', encoding="utf-8")
    selected_toolchain = toolchain_identity(build)
    subprocess.run(["lake", "build"], cwd=build, check=True)
    # Both checks read the completed build. Neither can publish a receipt alone.
    with ThreadPoolExecutor(max_workers=2) as executor:
        reachability = executor.submit(validate_module_reachability, build)
        kernel = executor.submit(
            subprocess.run, ["lake", "env", "leanchecker"], cwd=build, check=True
        )
        reachability.result()
        kernel.result()
    if toolchain_identity(build) != selected_toolchain:
        raise ValueError("Lean toolchain changed during build")
    _install_shared_runtime(build, selected_toolchain)
    record_build_receipt(ROOT / "formal", build, expected_toolchain=selected_toolchain)


def run_audits(
    formal: Path,
    build: Path,
    *,
    receipt_validator: Callable[[Path, Path], None] | None = None,
    candidate: bool = False,
    shard: int | None = None,
) -> None:
    """Elaborate intended statements and reject unexpected axioms."""
    invalidate_audit_receipt(build)
    if candidate:
        _receipt_path(build, ".formal-gate-axioms.json").write_text(
            '{"status":"running"}', encoding="utf-8"
        )
    validator = receipt_validator or validate_build_receipt
    validator(formal, build)
    validate_audits(formal, AUDITS)
    validate_audits(build, AUDITS)
    logs = Path(tempfile.mkdtemp(prefix="axiom-audits-", dir=build))
    print(f"Formal audit logs: {logs}", flush=True)
    selected_audits: tuple[Audit, ...] = AUDITS
    if shard is not None:
        if not candidate:
            raise ValueError("A partial axiom audit cannot publish a complete receipt")
        from .audit_shards import SHARD_COUNT, axiom_keys, partition

        keys = axiom_keys(tuple((item.path, item.theorem, item.log) for item in AUDITS))
        chosen = set(partition(keys, shard, SHARD_COUNT))
        selected_audits = tuple(
            item for item, key in zip(AUDITS, keys, strict=True) if key in chosen
        )
    audits = {item.path: item for item in selected_audits}

    def validate(source: str, result: subprocess.CompletedProcess[str]) -> None:
        item = audits[source]
        print(result.stdout, end="", flush=True)
        if result.stderr:
            print(result.stderr, file=sys.stderr, end="", flush=True)
        check(result.stdout, item.theorem)
        (logs / item.log).write_text(result.stdout, encoding="utf-8")

    _run_lean_batch(
        build, tuple(item.path for item in selected_audits), LEAN_STRICT_FLAGS, validate
    )
    for relative in (
        "Pollenomics/Data/Pairing.lean",
        "Tests/Data/PairingAudit.lean",
        ".lake/build/bin/pairing-checker",
    ):
        digest = hashlib.sha256()
        with (build / relative).open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        print(f"{digest.hexdigest()}  {relative}")
    validator(formal, build)
    receipt_name = (
        ".formal-gate-axioms.json" if candidate else ".formal-gate-audits.json"
    )
    if shard is None:
        _receipt_path(build, receipt_name).write_text(
            json.dumps(
                {
                    "build_receipt": _digest_file(build / ".formal-gate-build.json"),
                    "status": "passed",
                },
                sort_keys=True,
            ),
            encoding="utf-8",
        )
    else:
        from .audit_bundle import _run_identity
        from .audit_shards import SHARD_COUNT, axiom_keys
        from .audit_shards import candidate as shard_candidate

        head, run = _run_identity()
        keys = axiom_keys(tuple((item.path, item.theorem, item.log) for item in AUDITS))
        data = shard_candidate(
            (build / ".formal-gate-build.json").read_bytes(),
            keys,
            shard,
            SHARD_COUNT,
            kind="axioms",
            head=head,
            run=run,
        )
        _receipt_path(build, receipt_name).write_bytes(data)


def validate_checker_results(
    report: Path, required: tuple[tuple[str, str], ...]
) -> None:
    """Require every named compiled-checker test to have passed, not skipped."""
    try:
        cases = list(ElementTree.parse(report).iter("testcase"))
    except (OSError, ElementTree.ParseError) as error:
        raise ValueError("Formal checker test report is missing or invalid") from error
    for module, name in required:
        matches = [
            case
            for case in cases
            if case.get("classname") == module and case.get("name") == name
        ]
        if len(matches) != 1 or any(
            matches[0].find(kind) is not None
            for kind in ("skipped", "failure", "error")
        ):
            raise ValueError(f"Required checker test did not pass: {module}::{name}")


def validate_checker_loader_environment(
    build: Path, environment: Mapping[str, str]
) -> None:
    """Refuse loader overrides that could replace the receipt-bound runtime."""
    selected = "DYLD_LIBRARY_PATH" if sys.platform == "darwin" else "LD_LIBRARY_PATH"
    if environment.get(selected) != str(build / ".lake/build/lib/lean") or any(
        key.startswith(("LD_", "DYLD_")) and key != selected for key in environment
    ):
        raise ValueError("Checker loader environment differs from the verified build")


def prepare_consumer_environment(
    build: Path, *, environment_root: Path | None = None
) -> dict[str, str]:
    """Validate the audited build and prepare the owned frozen consumer environment."""
    validate_checker_ownership(ROOT, CHECKERS, CONSUMER_ARGS)
    validate_audit_receipt(ROOT / "formal", build)
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("PYTEST_", "LD_", "DYLD_"))
    }
    runtime_path = str(build / ".lake/build/lib/lean")
    env["DYLD_LIBRARY_PATH" if sys.platform == "darwin" else "LD_LIBRARY_PATH"] = (
        runtime_path
    )
    validate_checker_loader_environment(build, env)
    env["BIJUX_BOKESJON_REPOSITORY"] = str(ROOT)
    env["BIJUX_LRA_REQUIRE_HOSTED_WIDE"] = (
        "1" if os.environ.get("GITHUB_ACTIONS") == "true" else "0"
    )
    env["PYTHONPATH"] = str(ROOT / "packages/bijux-pollenomics-dev/src")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    for key, binary in CHECKER_ENV.items():
        executable = build / ".lake/build/bin" / binary
        if not executable.is_file() or not os.access(executable, os.X_OK):
            raise ValueError(f"Missing executable checker: {binary}")
        env[key] = str(executable)
    for key in (
        "BIJUX_LRA_REQUIRE_REGIONAL_CORRECTION",
        "BIJUX_LRA_REQUIRE_THREE_TAXON",
        "BIJUX_LRA_REQUIRE_PPE_BOX",
        "BIJUX_LRA_REQUIRE_RESAMPLING",
    ):
        env[key] = "1"
    environment = build if environment_root is None else environment_root
    if environment != build:
        if environment.is_symlink() or environment.parent != build:
            raise ValueError("Formal consumer environment must be owned by the build")
        environment.mkdir(exist_ok=True)
    for name in ("python", "uv-cache"):
        destination = environment / name
        if destination.is_symlink() or (
            destination.exists() and not destination.is_dir()
        ):
            raise ValueError(
                "Formal consumer environment or cache is linked or invalid"
            )
    env["UV_PROJECT_ENVIRONMENT"] = str(environment / "python")
    env["UV_CACHE_DIR"] = str(environment / "uv-cache")
    subprocess.run(
        [
            "uv",
            "sync",
            "--frozen",
            "--package",
            "bijux-pollenomics-lra",
            "--extra",
            "dev",
            "--no-default-groups",
            "--python",
            "3.11",
        ],
        cwd=ROOT,
        env=env,
        check=True,
    )
    subprocess.run(
        [
            "uv",
            "sync",
            "--frozen",
            "--package",
            "bijux-pollenomics-dev",
            "--no-default-groups",
            "--inexact",
            "--python",
            "3.11",
        ],
        cwd=ROOT,
        env=env,
        check=True,
    )
    return env


def run_consumers(build: Path) -> None:
    """Run the existing scientific consumer selection with same-build checkers."""
    env = prepare_consumer_environment(build)
    pytest_root = Path(tempfile.mkdtemp(prefix="consumer-tests-", dir=build))
    report = pytest_root / "checker-results.xml"
    subprocess.run(
        [
            "uv",
            "run",
            "--python",
            "3.11",
            "--no-sync",
            "python",
            "-m",
            "pytest",
            "--durations=20",
            *CONSUMER_ARGS,
            f"--rootdir={ROOT}",
            "packages/bijux-pollenomics-dev/tests/ci/formal/test_gate_owner.py",
            "packages/bijux-pollenomics-dev/tests/ci/formal/test_toolchain_identity.py",
            f"--basetemp={pytest_root / 'scratch'}",
            f"--junitxml={report}",
        ],
        cwd=ROOT,
        env=env,
        check=True,
    )
    validate_checker_results(report, REQUIRED_CONSUMER_TESTS)
    validate_audit_receipt(ROOT / "formal", build)


def main() -> None:
    """Run the requested formal verification stage."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "stage",
        choices=(
            "prepare",
            "build",
            "lint",
            "audits",
            "audits-transferred",
            "lint-transferred",
            "axioms-transferred",
            "lint-shard-transferred",
            "axioms-shard-transferred",
            "restore-transferred-runtime",
            "consumers",
            "consumers-sharded",
            "consumer-distributed",
            "consumer-reference",
            "check",
        ),
    )
    parser.add_argument("--build-root", type=Path)
    parser.add_argument(
        "--workers", type=int, choices=range(2, MAX_EXPERIMENTAL_WORKERS + 1)
    )
    parser.add_argument("--shard", type=int)
    parser.add_argument("--shard-count", type=int)
    parser.add_argument("--audit-manifest", type=Path)
    args = parser.parse_args()
    if args.workers is not None and args.stage != "consumers-sharded":
        parser.error("--workers applies only to experimental sharded consumers")
    if args.stage == "consumer-distributed":
        if args.shard is None or args.shard_count is None:
            parser.error("consumer-distributed requires --shard and --shard-count")
    elif args.stage in ("lint-shard-transferred", "axioms-shard-transferred"):
        if args.shard is None or args.shard_count != 2 or not 0 <= args.shard < 2:
            parser.error(
                "formal audit shards require --shard 0 or 1 and --shard-count 2"
            )
    elif args.stage == "consumer-reference":
        if args.shard is not None or args.shard_count is None:
            parser.error("consumer-reference requires only --shard-count")
    elif args.shard is not None or args.shard_count is not None:
        parser.error(
            "shard arguments apply only to distributed consumers or their reference"
        )
    if (
        args.stage
        in (
            "audits-transferred",
            "lint-transferred",
            "axioms-transferred",
            "lint-shard-transferred",
            "axioms-shard-transferred",
        )
        and args.audit_manifest is None
    ):
        parser.error("transferred verification requires --audit-manifest")
    if args.audit_manifest is not None and args.stage not in (
        "audits-transferred",
        "lint-transferred",
        "axioms-transferred",
        "lint-shard-transferred",
        "axioms-shard-transferred",
        "restore-transferred-runtime",
    ):
        parser.error("--audit-manifest applies only to transferred audit inputs")
    if args.stage == "prepare":
        if args.build_root is None:
            raise ValueError("Prepare requires an explicit new build root")
        _prepare(args.build_root)
        return
    if args.stage == "check" and args.build_root is None:
        artifacts = ROOT / "artifacts"
        if artifacts.is_symlink():
            raise ValueError("Formal artifact root cannot be a link")
        artifacts.mkdir(exist_ok=True)
        build = _prepare(
            Path(tempfile.mkdtemp(prefix="formal-gate-", dir=artifacts)), exists=True
        )
    else:
        if args.build_root is None:
            raise ValueError("Stage requires an explicit build root")
        build = _owned_root(args.build_root)
    print(f"Formal gate build root: {build}", flush=True)
    lock = build / ".formal-gate.lock"
    if lock.is_symlink() or (
        lock.exists() and (not lock.is_file() or lock.stat().st_nlink != 1)
    ):
        raise ValueError("Formal gate lock cannot be linked or invalid")
    with lock.open("a") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.stage in ("check", "build"):
            run_build(build)
        if args.stage == "lint":
            run_lint(ROOT / "formal", build)
        if args.stage in ("check", "audits"):
            run_audit_stage(build)
        if args.stage == "restore-transferred-runtime":
            restore_transferred_runtime(ROOT / "formal", build, args.audit_manifest)
        if args.stage in (
            "audits-transferred",
            "lint-transferred",
            "axioms-transferred",
            "lint-shard-transferred",
            "axioms-shard-transferred",
        ):
            from .audit_bundle import _run_identity, validate_subset

            if args.audit_manifest is None:
                raise ValueError("Transferred audit manifest is missing")
            manifest_path = args.audit_manifest
            if manifest_path.is_symlink() or not manifest_path.is_file():
                raise ValueError("Transferred audit manifest must be a regular file")
            manifest = manifest_path.read_bytes()
            head, run = _run_identity()

            def validate_transferred(formal: Path, candidate: Path) -> None:
                if manifest_path.read_bytes() != manifest:
                    raise ValueError("Transferred audit manifest changed")
                validate_subset(formal, candidate, manifest, head=head, run=run)

            if args.stage == "lint-transferred":
                invalidate_audit_receipt(build)
                run_lint(
                    ROOT / "formal",
                    build,
                    False,
                    receipt_validator=validate_transferred,
                )
            elif args.stage == "lint-shard-transferred":
                from .audit_shards import SHARD_COUNT, source_keys
                from .audit_shards import candidate as shard_candidate

                if args.shard is None:
                    raise ValueError("Source audit shard is missing")
                receipt = _receipt_path(build, ".formal-gate-lint.json")
                receipt.write_text('{"status":"running"}', encoding="utf-8")
                invalidate_audit_receipt(build)
                run_lint(
                    ROOT / "formal",
                    build,
                    False,
                    receipt_validator=validate_transferred,
                    shard=args.shard,
                )
                keys = source_keys(build, tuple(item.path for item in AUDITS))
                if _run_identity() != (head, run):
                    raise ValueError("Source audit checkout identity changed")
                receipt.write_bytes(
                    shard_candidate(
                        (build / ".formal-gate-build.json").read_bytes(),
                        keys,
                        args.shard,
                        SHARD_COUNT,
                        kind="sources",
                        head=head,
                        run=run,
                    )
                )
            elif args.stage in ("axioms-transferred", "axioms-shard-transferred"):
                run_axiom_stage(
                    build,
                    receipt_validator=validate_transferred,
                    candidate=True,
                    shard=args.shard
                    if args.stage == "axioms-shard-transferred"
                    else None,
                )
            else:
                run_audit_stage(build, receipt_validator=validate_transferred)
        if args.stage in ("check", "consumers"):
            run_consumers(build)
        if args.stage == "consumers-sharded":
            from .consumer_execution import run_sharded_consumers

            print("Running isolated formal consumer workers.", flush=True)
            if args.workers is None:
                run_sharded_consumers(build)
            else:
                run_sharded_consumers(build, worker_count=args.workers)
        if args.stage == "consumer-reference":
            from .consumer_execution import run_reference_plan

            if args.shard_count is None:
                raise ValueError("Reference shard count is missing")
            print("Collecting the audited full-checkout reference plan.", flush=True)
            run_reference_plan(build, count=args.shard_count)
        if args.stage == "consumer-distributed":
            from .consumer_execution import run_distributed_consumer

            if args.shard is None or args.shard_count is None:
                raise ValueError("Distributed shard identity is missing")
            print(
                "Running one audited consumer shard; aggregate validation is required.",
                flush=True,
            )
            run_distributed_consumer(build, shard=args.shard, count=args.shard_count)


if __name__ == "__main__":
    main()
