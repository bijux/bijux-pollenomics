"""Inventory the Swedish results index and explicitly unreviewed entrypoints."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from typing import Any

from bijux_pollenomics.analysis.fieldwork.land_use import vegetation
from bijux_pollenomics.reporting.modeled_context import metric_families

from . import acceptance_error, classification, partition_check, precision_controls

INDEX = Path("reports/science/swedish-landscape-results/README.md")
OWNER = Path(
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/precision_catalog.py"
)
COMPONENT = Path(
    "reports/science/swedish-landscape-history/component-change/precision-inventory.json"
)
# Reviewed identities, not an assertion that the index enumerates every result.
CLASSES = {
    "reports/science/swedish-landscape-history/README.md": "regional modeled vegetation histories",
    "reports/science/swedish-landscape-history/represented-cells/README.md": "represented-cell contrasts",
    "reports/science/swedish-landscape-history/country-allocation/README.md": "country-intersection allocation bounds",
    "reports/science/swedish-landscape-history/atlas/README.md": "modeled grid and site atlas",
    "reports/science/swedish-landscape-history/cell-histories/README.md": "individual modeled cell histories",
    "reports/science/swedish-landscape-history/joint-directions/README.md": "paired component directions",
    "reports/science/swedish-landscape-history/kk10-native/README.md": "native land-use source values",
    "reports/science/swedish-landscape-history/temporal-support/README.md": "time-support and source values",
    "reports/science/swedish-landscape-history/spatial-support/README.md": "native spatial support balances",
    "reports/science/swedish-landscape-history/land-use-comparison/README.md": "pollen and land-use comparison support",
    "reports/science/swedish-landscape-history/land-use-openness/README.md": "conditional common-area openness allocations",
    "reports/science/swedish-landscape-history/contrast-calendar/README.md": "published-window contrasts",
    "reports/science/swedish-landscape-history/component-change/README.md": "modeled component changes",
    "reports/science/swedish-landscape-history/open-land-definitions/README.md": "published open-land definition comparisons on matched modeled cells",
    "reports/science/pollen-reconstruction/swedish-regional-comparison/README.md": "regional operator comparison",
    "reports/science/swedish-landscape-history/turnover/README.md": "modeled cover turnover",
    "docs/report/pollen-reconstruction/swedish-observed-site-profiles/README.md": "native-depth observed pollen and conditional historical endpoint accounting",
}
PATTERN = re.compile(r"^- \[([^]]+)\]\(([^)]+)\)")


POLLEN_INDEX = Path("docs/report/pollen-reconstruction/README.md")
EVIDENCE_INDEX = {
    "reports/science/pollen-reconstruction/bussjosjon-panel-eligibility/README.md": "private native pollen support and conditional panel limitations; no new numerical result class",
    "reports/science/pollen-reconstruction/swedish-selection-attrition/README.md": "private fixed-source attrition accounting with unavailable model evidence; no new numerical result class",
    "docs/report/source-relations/neotoma/cereal-observability/README.md": "private literal reporting-status feature; taxonomy prerequisite and complete observability issue remain open; no new numerical result class",
    "docs/report/pollen-reconstruction/swedish-site-plates/README.md": "early private source observation presentation; no approved chronology, fitted reconstruction or fully measured/modelled site",
    "reports/science/swedish-landscape-history/contributor-turnover/README.md": "published source sequence flags without authenticated historical fit membership",
    "docs/report/pollen-reconstruction/swedish-national-execution/README.md": "registered-source execution accounting without national model or scientific admission",
    "docs/report/source-relations/neotoma/swedish-source-register/README.md": "bounded registered source frame and unresolved physical identities",
    "docs/report/source-relations/neotoma/swedish-source-use/README.md": "source-specific private use and release limitations",
    "docs/report/source-relations/landclim/swedish-publication-bridge/README.md": "source and publication grid membership evidence",
    "docs/report/pollen-reconstruction/swedish-depositional-context/README.md": "source depositional labels without receptor-model admission",
    "docs/report/source-relations/neotoma/swedish-count-balance/README.md": "source observation counts without an admitted terrestrial denominator",
    "docs/report/source-relations/neotoma/swedish-recent-age-support/README.md": "source age and collection-date support evidence",
    "docs/report/source-relations/neotoma/swedish-cereal-laboratory/README.md": "source notes, conditional laboratory-evidence witnesses and private Krageholm channel correspondence",
    "docs/report/source-relations/neotoma/swedish-dating-control-lineage/README.md": "dating-control provenance without assumed independence",
    "docs/report/pollen-reconstruction/swedish-local-operator-comparison/README.md": "conditional private numerical comparison without field validation",
    "docs/report/pollen-reconstruction/swedish-temporal-pooling/README.md": "private native-aliquot diagnostics, synthetic pooling comparison and unassessed source windows",
    "reports/science/pollen-reconstruction/swedish-receptor-response-support/README.md": "conditional fixed-count receptor and cutoff diagnostics with source-period refusals",
    "reports/science/pollen-reconstruction/swedish-frozen-prediction-scores/README.md": "prior-exposed observed-pollen evaluation with native source census and population-specific ranking custody",
    "reports/science/pollen-reconstruction/swedish-figure-lineage/README.md": "private trace for existing marks and source boundaries; no new numerical result class",
    "reports/science/pollen-reconstruction/swedish-land-use-lineage/README.md": "source ancestry and independent-validation boundary evidence",
    "docs/report/source-relations/neotoma/swedish-repeat-datasets/README.md": "repeat-source identity and comparison evidence",
    "reports/science/pollen-reconstruction/swedish-counting-protocol/README.md": "conditional counting-protocol evidence",
    "reports/science/pollen-reconstruction/swedish-ppe-reference-conversion/README.md": "within-profile reference covariance and historical printed correspondence without regional eligibility",
    "reports/science/pollen-reconstruction/swedish-prediction-scale-epochs/README.md": "source-bound Swedish conditional prediction scoring compared on matching scale epochs and site-window support",
    "docs/report/source-relations/neotoma/swedish-chronology-recovery/README.md": "chronology source-gap and conditional recovery evidence",
}
OBSERVED_PROFILE = (
    "docs/report/pollen-reconstruction/swedish-observed-site-profiles/README.md"
)
OBSERVED_PROFILE_LIMITS = {
    "precision_review": "documented_account_limits_only",
    "sampling_uncertainty": "not estimated; native record counts and logical completion bounds are not independent sampling probabilities",
    "scientific_uncertainty": "terrestrial denominator, reviewed cereal/open-land classes, approved chronologies and calendar recurrence remain unestablished",
    "model_scenarios": "unreviewed pinned historical lookup and source-point windows remain separate from depth evidence",
}
COMPONENT_FIELDS = (
    "rounding",
    "numerical_approximation",
    "sampling_uncertainty",
    "scientific_uncertainty",
    "model_scenarios",
)


def _unknown_account(path: str, *, kind: str) -> dict[str, Any]:
    return {
        "entrypoint": path,
        "account_kind": kind,
        "result_class": None,
        "precision_review": "not_yet_assessed",
        **dict.fromkeys(COMPONENT_FIELDS, "not_yet_assessed"),
        "dependency_and_correlation_assumptions": "not_established; no independent-probability combination",
        "total_scientific_error_interval": None,
        "candidate_accuracy_rule": "not_evaluated_without_matched_reference_and_prospective_protocol",
    }


def _reader_target(root: Path, parent: Path, value: str) -> str | None:
    value = value.split("#", 1)[0]
    prefix = "https://github.com/bijux/bijux-pollenomics/blob/main/"
    if value.startswith(prefix):
        target = root / value.removeprefix(prefix)
    elif "://" in value:
        return None
    else:
        target = parent / value
    if target.suffix != ".md":
        return None
    if target.is_symlink() or not target.resolve().is_relative_to(root):
        raise ValueError("Published reader escapes its ordinary repository source")
    relative = target.resolve().relative_to(root).as_posix()
    if not relative.startswith(("docs/report/", "reports/science/")):
        raise ValueError("Published reader is outside the scientific account namespace")
    return relative


# These statements summarize the linked account, not an independent numerical
# certificate or a claim that every output in the account has been audited.
ACCOUNT_LIMITS = {
    "reports/science/swedish-landscape-history/open-land-definitions/README.md": {
        "sampling_uncertainty": "not quantified for represented modeled cells",
        "scientific_uncertainty": "joint endpoint, taxon and cross-edition uncertainty are unavailable",
        "model_scenarios": "exact definition comparisons on matched published grid cells and windows; no measured or newly reconstructed cover",
    },
    "reports/science/swedish-landscape-history/README.md": {
        "rounding": "source and display rounding are not quantified in this account",
        "numerical_approximation": "weighted means use source values; no general numerical error bound is claimed",
        "sampling_uncertainty": "spatial minima and maxima are not confidence or prediction intervals",
        "scientific_uncertainty": "joint covariance and matched independent observations remain unavailable",
        "model_scenarios": "alternative latitude bands and changing cell support are not probabilistic samples",
    },
    "reports/science/swedish-landscape-history/represented-cells/README.md": {
        "rounding": "source and display rounding are not quantified in this account",
        "numerical_approximation": "a fixed-cohort mean was independently recomputed; no general error bound is reported",
        "sampling_uncertainty": "not quantified in this account",
        "scientific_uncertainty": "source-age uncertainty and matched independent observations remain unestablished",
        "model_scenarios": "fixed, endpoint and both-high rosters are alternative represented-support cohorts",
    },
    "reports/science/swedish-landscape-history/cell-histories/README.md": {
        "rounding": "source and display rounding are not quantified in this account",
        "numerical_approximation": "source rows were reconciled; this is not a numerical error bound",
        "sampling_uncertainty": "not quantified in this account",
        "scientific_uncertainty": "chronology, within-cell allocation and model uncertainty are unresolved",
        "model_scenarios": "the catalogue-label screen is conditional and does not identify historical participation",
    },
    "reports/science/swedish-landscape-history/turnover/README.md": {
        "rounding": "source and display rounding are not quantified in this account",
        "numerical_approximation": "an independent source-row recomputation is reported, not a general error bound",
        "sampling_uncertainty": "no uncertainty interval is inferred",
        "scientific_uncertainty": "joint uncertainty and independent vegetation observations are unavailable",
        "model_scenarios": "fixed represented-cell support and five source-defined groups are conditional",
    },
    "reports/science/swedish-landscape-history/contrast-calendar/README.md": {
        "rounding": "source and display rounding are not quantified in this account",
        "numerical_approximation": "exact signs refer to retained modeled values; a general numerical bound is not reported",
        "sampling_uncertainty": "joint temporal uncertainty is unresolved",
        "scientific_uncertainty": "source sample identities, collection dates and age bounds are not established for the comparison",
        "model_scenarios": "fixed and endpoint rosters and the illustrative 1750 CE boundary are declared alternatives",
    },
    "reports/science/swedish-landscape-history/atlas/README.md": {
        "rounding": "the atlas uses unrounded modeled caption inputs; display rounding is not assessed here",
        "numerical_approximation": "geometry roundtrip and source reconciliation are checks, not general numerical bounds",
        "sampling_uncertainty": "not assessed by the atlas account",
        "scientific_uncertainty": "site identity, local fits and external model matches remain unresolved",
        "model_scenarios": "fixed and high-quality cohorts are support alternatives, not probability-weighted draws",
    },
    "reports/science/swedish-landscape-history/kk10-native/README.md": {
        "rounding": "packed int16 values use a float32 scale near 0.0001; the account does not bound original source rounding",
        "numerical_approximation": "reader agreement and raster sentinel checks are not an error or source-truth certificate",
        "sampling_uncertainty": "the source is one scenario and does not supply an ensemble spread",
        "scientific_uncertainty": "datum, historical land mask and interval meaning remain unqualified",
        "model_scenarios": "point-label means and the land-fraction example use explicitly declared conventions",
    },
    "reports/science/swedish-landscape-history/temporal-support/README.md": {
        "rounding": "source and display rounding are not quantified in this account",
        "numerical_approximation": "point-label means are reproduced from packed sums; no general error bound is reported",
        "sampling_uncertainty": "not assessed for the time-label inventory",
        "scientific_uncertainty": "point-label interval semantics and HYDE calendar and identity remain unresolved",
        "model_scenarios": "interpolation and missing-exposure controls are synthetic assumptions, not admitted HYDE values",
    },
    "reports/science/swedish-landscape-history/land-use-comparison/README.md": {
        "rounding": "the displayed pollen-only change is rounded; a source-rounding bound is not reported",
        "numerical_approximation": "source keys and native point-label counts are reconciled; this is not a general numerical error bound",
        "sampling_uncertainty": "not quantified for the pollen-only contrast",
        "scientific_uncertainty": "joint scientific uncertainty, independent evidence and a common estimand remain unavailable",
        "model_scenarios": "all cross-source numerical comparisons are withheld; the 25-grid contrast is pollen-only",
    },
    "reports/science/swedish-landscape-history/land-use-openness/README.md": {
        "rounding": "the reader displays six-decimal source cover; source measurement rounding is not quantified",
        "numerical_approximation": "exact rational common-area witnesses use retained source decimals; the published source's upstream numerical error is unquantified",
        "sampling_uncertainty": "not supplied for the conditional allocation or its physical bounds",
        "scientific_uncertainty": "ecological openness ranges, chronology support and independent matched use evidence remain unqualified",
        "model_scenarios": "the used-area paths and management classes are conditional unweighted assumptions, not probabilities or measured land-use histories",
    },
    "reports/science/swedish-landscape-history/country-allocation/README.md": {
        "rounding": "reported range endpoints are rounded outward; source rounding is not quantified",
        "numerical_approximation": "exact fractions after binary64 polygon areas; no geometric error bound is established",
        "sampling_uncertainty": "allocation ranges are not sampling intervals",
        "scientific_uncertainty": "source and boundary uncertainty are not quantified",
        "model_scenarios": "older and younger within-cell allocations vary independently; marginal extrema are not jointly asserted",
    },
    "reports/science/swedish-landscape-history/joint-directions/README.md": {
        "rounding": "0.001 percentage-point small-change threshold is a scenario, not source precision",
        "numerical_approximation": "signs use retained source values; a general numerical error bound is not established",
        "sampling_uncertainty": "joint endpoint and component uncertainty is unavailable",
        "scientific_uncertainty": "independent matched vegetation evidence is unavailable",
        "model_scenarios": "small-change threshold is an unweighted sensitivity",
    },
    "reports/science/swedish-landscape-history/spatial-support/README.md": {
        "rounding": "source rounding is not quantified in this account",
        "numerical_approximation": "administrative area residual is a numerical reconciliation, not a geometric error bound",
        "sampling_uncertainty": "not assessed for the spatial balance",
        "scientific_uncertainty": "native datum, shoreline and terrestrial mask remain unqualified",
        "model_scenarios": "inferred native edges and administrative intersections are conditional geometry assumptions",
    },
    "reports/science/pollen-reconstruction/swedish-regional-comparison/README.md": {
        "rounding": "the retained rounded host table is compared within 0.000501 percentage points",
        "numerical_approximation": "case-specific rational comparison and tolerance; not a general floating-point error proof",
        "sampling_uncertainty": "not assessed by the arithmetic comparison",
        "scientific_uncertainty": "chronology, physical transport and ecological applicability remain conditional",
        "model_scenarios": "one-percent weight boxes are deterministic sensitivities, not empirical intervals",
    },
}

ADDITIONAL_LIMITS = {
    "docs/report/pollen-reconstruction/swedish-conditional-love/README.md": {
        "result_class": "conditional local two-taxon inversion",
        "sampling_uncertainty": "conditional fixed-N multinomial counting with shared PPE; count–PPE cross-covariance is assumed zero",
        "scientific_uncertainty": "chronology, radius, mask and model assumptions are not included in delta standard errors",
        "model_scenarios": "three abundance-density ratios are scenarios, not independent experiments or probabilities",
    },
    "docs/report/pollen-reconstruction/swedish-direct-pollen/native-codetection/README.md": {
        "result_class": "native sample co-detection accounting",
        "sampling_uncertainty": "not assessed for the retained co-detection accounting",
        "scientific_uncertainty": "pooled positivity is distinct from a reported same-sample witness",
        "model_scenarios": "retained three-dataset point-age bins are a bounded source population",
    },
    "docs/report/pollen-reconstruction/swedish-direct-pollen/persistence/README.md": {
        "result_class": "retrospective pollen persistence comparison",
        "sampling_uncertainty": "no uncertainty interval is estimated from the three sites",
        "scientific_uncertainty": "exposed inputs and outcomes do not establish prospective predictive skill",
        "model_scenarios": "older-bin persistence and spatial predictions use matched available site bins",
    },
    "docs/report/pollen-reconstruction/swedish-grouped-forward-development/README.md": {
        "result_class": "source-group-withheld forward-pollen development",
        "sampling_uncertainty": "empirical interval coverage is not established",
        "scientific_uncertainty": "chronology intervals, basin geometry and PPE transfer are not validated",
        "model_scenarios": "five profiles and two grouping rules reuse 21 target windows; 210 scores are not independent observations",
    },
    "docs/report/pollen-reconstruction/swedish-native-chronology-contrast/README.md": {
        "result_class": "same-core alternative chronology contrasts",
        "sampling_uncertainty": "original paired standard errors remain unavailable without cross-chronology covariance; a separate per-sample scenario is conditional",
        "scientific_uncertainty": "the comparison supplies neither chronology probabilities nor an age-error posterior",
        "model_scenarios": "native chronology alternatives are not weighted by probability or ranked by accuracy",
    },
    "docs/report/pollen-reconstruction/swedish-observed-common-panel/README.md": {
        "result_class": "conditional common-panel regional estimates",
        "sampling_uncertainty": "fixed-panel multinomial and shared PPE covariances are conditional; empirical coverage and cross-window covariance are not established",
        "scientific_uncertainty": "grid association, chronology, basin radius and transport remain assumptions",
        "model_scenarios": "finite radius and wind alternatives are not a joint uncertainty posterior",
    },
    "docs/report/pollen-reconstruction/swedish-observed-lake-panels/README.md": {
        "result_class": "conditional lake-panel regional estimates",
        "sampling_uncertainty": "fixed-total multinomial counts and diagonal PPE covariance are assumptions; cross-window covariance is not supplied",
        "scientific_uncertainty": "chronology, physical geometry and model transfer remain conditional",
        "model_scenarios": "radius and wind alternatives are sensitivity scenarios, not empirical interval coverage",
    },
    "docs/report/pollen-reconstruction/swedish-parameter-transfer-scenarios/README.md": {
        "result_class": "conditional taxon and parameter-transfer scenarios",
        "sampling_uncertainty": "conditional delta standard errors omit taxonomy, sparse reporting, chronology and basin uncertainty",
        "scientific_uncertainty": "all 267 retained point ages lack raw bounds; taxonomic transfer and source-use review remain open",
        "model_scenarios": "zero-fill and generic-to-specific mappings are explicit unweighted hypotheses",
    },
    "docs/report/pollen-reconstruction/swedish-static-basin-scenarios/README.md": {
        "result_class": "static-basin reconstruction scenarios",
        "sampling_uncertainty": "conditional counting variance and assumed PPE covariance exclude chronology and geometry uncertainty",
        "scientific_uncertainty": "historical core identity, basin geometry and transport remain conditional",
        "model_scenarios": "static basin alternatives are sensitivities, not probability intervals",
    },
    "reports/science/swedish-landscape-history/agricultural-indicators/README.md": {
        "result_class": "regional modeled agricultural indicators",
        "sampling_uncertainty": "spatial minima and maxima across grids are not confidence or prediction intervals",
        "scientific_uncertainty": "indicator taxa do not measure pasture area, grazing intensity or agricultural land use",
        "model_scenarios": "latitude bands and retained modeled grids define represented support",
    },
}


# Units refer to the retained result, not to an inferred vegetation estimand.
RESULT_UNITS = {
    **dict.fromkeys(
        (
            "reports/science/swedish-landscape-history/README.md",
            "reports/science/swedish-landscape-history/represented-cells/README.md",
            "reports/science/swedish-landscape-history/country-allocation/README.md",
            "reports/science/swedish-landscape-history/atlas/README.md",
            "reports/science/swedish-landscape-history/cell-histories/README.md",
            "reports/science/swedish-landscape-history/joint-directions/README.md",
            "reports/science/swedish-landscape-history/contrast-calendar/README.md",
            "reports/science/swedish-landscape-history/component-change/README.md",
        ),
        "modeled cover percent; differences and deterministic cover bounds in percentage points; BP source-window labels are years before 1950",
    ),
    "reports/science/swedish-landscape-history/land-use-comparison/README.md": "LandClim modeled cover percent and changes percentage points; KK10 unit land-use fractions and native BP point-label counts; HYDE numerical comparison unavailable",
    "reports/science/swedish-landscape-history/land-use-openness/README.md": "LandClim source cover percent; exact conditional used/open-area fractions on one whole-cell denominator; BP source-window labels in years",
    "reports/science/swedish-landscape-history/kk10-native/README.md": "native packed integers and decoded unit land-use fractions; source point labels in BP years",
    "reports/science/swedish-landscape-history/temporal-support/README.md": "pollen modeled cover percent; KK10 unit-fraction point-label means; source-label counts and BP years, not inferred durations",
    "reports/science/swedish-landscape-history/spatial-support/README.md": "square metres for areas/residuals; unit land-use fractions for means/allocation bounds",
    "reports/science/pollen-reconstruction/swedish-regional-comparison/README.md": "conditional cover/SE as fractions or explicitly converted percent/percentage points; covariance fraction squared",
    "reports/science/swedish-landscape-history/turnover/README.md": "half-sum of absolute modeled changes and contrasts in percentage points; no area-conversion estimate",
}

ADDITIONAL_NUMERICS = {
    "open-land-definitions": (
        "published source grid-cell percentage cover and paired percentage-point changes",
        "source decimal terms and both printed composition residuals are retained; displayed figure labels are rounded",
        "source-bound arithmetic on published source values, with no total error bound or scientific uncertainty interval",
        (
            "cover-dictionary.json",
            "cell-definitions.csv",
            "paired-directions.csv",
            "class-balance.svg",
            "receipt.json",
        ),
    ),
    "swedish-conditional-love": (
        "cover/SE in conditional two-taxon fractions; covariance fraction squared; lambda dimensionless",
        "Displayed decimals and approximate lambda endpoints are presentation precision; upstream source rounding is unquantified. Exact serialized endpoint residuals are distinguished from binary64 zero.",
        "The account reports Decimal50 inverse/covariance checks and four finite-depth annulus-factor checks (maximum factor difference about 5.71e-12). Quadrature estimates are nonrigorous; exact rational identifiability checks do not enclose physical/model error.",
        ("report.json", "identifiability.json", "source-proof.json"),
    ),
    "native-codetection": (
        "integer sample/bin/taxon-pair/witness counts; reported NISP and Boolean relations, not pollen percentages",
        "Integer finite-relation totals require no display-rounding interval; original measurement rounding/precision is not recovered.",
        "Native source hashes and ownership are checked before the finite Lean witness/completion checks; decoding, bin assignment and executable identity are outside those proofs. No floating-point or biological error bound is inferred.",
        (),
    ),
    "persistence": (
        "MAE in observed 31-taxon pollen fractions; Hellinger dimensionless; conditional multinomial deviance dimensionless",
        "Reader MAE decimals are rounded displays; original source rounding is unquantified and zero predicted support retains null deviance rather than smoothing.",
        "The account reports a separate decimal comparison of the four means within1e-15 fraction units. Its Lean control checks bin/site-label separation, excluding score arithmetic and source parsing; no general numerical enclosure is established.",
        (),
    ),
    "swedish-grouped-forward-development": (
        "literal two-taxon pollen fractions; L1 fraction error and per-taxon error in percentage points; squared error fraction squared; multinomial negative log likelihood dimensionless",
        "Tabulated L1/per-taxon losses are rounded displays; saved score/source rounding has no certified enclosure.",
        "The account reports Decimal50/exact-integer checks of 1,890 saved scores (maximum discrepancy 1.1833e-11, tolerance 2e-9 absolute+2e-10 relative) and a separate prediction equation check. These case-specific tolerances are not confidence levels or a general physical/numerical bound.",
        ("report.json", "source-proof.json"),
    ),
    "swedish-native-chronology-contrast": (
        "conditional two-taxon cover fractions; displayed changes/SE in percentage points; covariance in squared cover fractions; native BP ages in years",
        "Displayed extrema/SE are rounded; upstream age/count/PPE precision is not established by the serialized digits.",
        "The retained comparison reports Decimal50 discrepancies below 2.04e-16 for cover/contrast checks at 2e-13 tolerance. The distinct joint aliquot scenario reports covariance discrepancy below 1.15e-18; neither is a global rounding enclosure or a chronology-error model.",
        ("report.json", "paired-uncertainty.json", "paired-uncertainty-source.json"),
    ),
    "swedish-observed-common-panel": (
        "two-taxon panel cover/SE in fractions; within-result covariance fraction squared; displayed panel changes in percentage points; physical response in its retained model units",
        "Reader fractions are rounded for display; source input rounding is unquantified and published 31-taxon percentage-point units are kept distinct from normalized two-taxon fractions.",
        "The account reports Decimal50 cover/covariance discrepancies up to 2.220446049250313e-16/1.3877787807814457e-17 and 150 independent factor tuples with maximum difference 1.4675954895793097e-11. Factor/convergence diagnostics are nonrigorous, not certified enclosures.",
        (
            "report.json",
            "physical-factor-qualification.json",
            "published-model-comparison.json",
        ),
    ),
    "swedish-observed-lake-panels": (
        "two-taxon cover/SE in fractions; covariance fraction squared; panel ratios dimensionless; stated changes percentage points",
        "Reader fractions are rounded displays; the exact 1-q complement used by the separate Gram scenario is distinct from independently serialized floating-point complements. Source rounding is unquantified.",
        "The account reports Decimal50 cover/covariance differences up to 2.220446049250313e-16/6.938893903907228e-18 and 284 factor tuples with maximum difference 7.875591845341035e-11. The separate shared-PPE check uses 1e-12 fraction-squared consistency tolerance, not a certified numerical/physical enclosure.",
        (
            "report.json",
            "physical-factor-qualification.json",
            "published-model-comparison.json",
        ),
    ),
    "swedish-parameter-transfer-scenarios": (
        "conditional mapped-panel cover/SE in fractions; covariance fraction squared; count-mass coverage percent and scenario changes percentage points; NISP counts",
        "Displayed count-coverage and scenario changes are rounded; source measurement/parameter rounding is not quantified by byte-identical writer reproduction.",
        "The reader reports selected independent scalar differences 3.33e-16 for ratios, 1.735e-18 counting covariance and 1.084e-19 PPE covariance; 300 physical tuples differ by at most 1.5019e-11. Selected scalar checks are not all-profile independent covariance checks; quadrature diagnostics do not enclose physical error.",
        (
            "report.json",
            "execution/independent-source-mask-review.json",
            "execution/independent-physical-response-review.json",
        ),
    ),
    "swedish-static-basin-scenarios": (
        "direct/corrected taxon-panel fractions; displayed cover percent, SE/changes percentage points; covariance fraction squared; reported pollen NISP counts",
        "The reader's example percentages and SE are rounded; raw measurement and parameter precision are not established by those digits.",
        "The account reports 385 scalar inverse/count/PPE controls, 77 zero-PPE controls and 55 physical factors with maximum discrepancy 7.50e-11. Native-R comparison tolerances 1e-8 absolute/2e-12 relative are consistency thresholds, not global error bounds or confidence levels.",
        ("report.json", "execution/independent-math-review.json"),
    ),
    "agricultural-indicators": (
        "modeled cover percent, changes percentage points; spatial extrema in cover percent; BP windows in years",
        "Displayed two-decimal endpoints are rounded summaries; original source rounding is unquantified. Same-cell cereal extrema, not independently summed component extrema, retain the actual grouped support.",
        "The reader reports an independent archive reconciliation of 2,250 rows, six metrics and 650 dispositions plus byte-identical export replay; it supplies no general numerical-error enclosure or regional covariance.",
        ("result.json", "independent-check.json", "protocol.json"),
    ),
    "swedish-observed-site-profiles": (
        "literal native measurement units and exact decimal tokens; integer-NISP eligibility separate; source depth midpoint centimetres; native record/sample/window counts and logical completion fractions",
        "Native decimal tokens are preserved; original measurement precision is unrecovered. Scatter coordinates and labels are display approximations without a scientific rounding bound; missing cells are never measured zeros.",
        "The reader reports identity/token/state reconciliation of 170,036 source occurrences and pinned historical witness accounting. Logical sample/window completion bounds are exact finite possibilities, not occurrence probabilities; no terrestrial percentage, cover, chronology or numerical model-error interval is inferred.",
        (),
    ),
}


def _qualify_result(root: Path, entry: dict[str, Any], sources: dict[str, str]) -> None:
    relative = str(entry["entrypoint"])
    directory = Path(relative).parent
    records = [relative]
    if relative in RESULT_UNITS:
        entry["units"] = RESULT_UNITS[relative]
        if directory.name == "land-use-openness":
            records.extend(
                (directory / name).as_posix()
                for name in ("account.json", "receipt.json")
            )
    else:
        units, rounding, numerical, products = ADDITIONAL_NUMERICS[directory.name]
        entry.update(units=units, rounding=rounding, numerical_approximation=numerical)
        records.extend((directory / name).as_posix() for name in products)
    entry["precision_sources"] = []
    for name in records:
        sources[name] = _digest(root / name)
        entry["precision_sources"].append({"path": name, "sha256": sources[name]})
    entry["assessment_scope"] = (
        "source-qualified retained-reader/product assessment; does not rerun or independently certify the underlying model/oracle"
    )


def _digest(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Missing or unsafe catalog source: {path}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(repository: Path) -> dict[str, Any]:
    """Account for current declared results and keep evidence readers distinct."""
    root = repository.resolve()
    owner = root / OWNER
    if __file__ is None or Path(__file__).resolve() != owner.resolve():
        raise ValueError("Catalog owner differs from selected checkout")
    tracked = set(
        subprocess.check_output(
            [
                "git",
                "-C",
                str(root),
                "ls-files",
                "-z",
                "--",
                "docs/report",
                "reports/science",
            ],
        )
        .decode()
        .strip("\0")
        .split("\0")
    )
    sources = {
        str(INDEX): _digest(root / INDEX),
        str(POLLEN_INDEX): _digest(root / POLLEN_INDEX),
        str(OWNER): _digest(owner),
    }
    for module, name in (
        (acceptance_error, "acceptance_error.py"),
        (precision_controls, "precision_controls.py"),
    ):
        filename = module.__file__
        if filename is None:
            raise ValueError("Precision control owner is unavailable")
        module_path = Path(filename).resolve()
        expected = owner.with_name(name)
        if module_path != expected.resolve():
            raise ValueError("Precision control owner differs from selected checkout")
        sources[module_path.relative_to(root).as_posix()] = _digest(module_path)
    dependencies = (
        (classification, owner.with_name("classification.py")),
        (partition_check, owner.with_name("partition_check.py")),
        (
            metric_families,
            root
            / "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/modeled_context/metric_families.py",
        ),
        (
            vegetation,
            root
            / "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/fieldwork/land_use/vegetation.py",
        ),
    )
    for dependency, dependency_path in dependencies:
        filename = dependency.__file__
        if filename is None or Path(filename).resolve() != dependency_path.resolve():
            raise ValueError("Numerical dependency differs from selected checkout")
        sources[dependency_path.relative_to(root).as_posix()] = _digest(dependency_path)
    entries: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []
    seen: set[str] = set()
    for line in (
        (root / INDEX)
        .read_text()
        .split("<!-- scientific-verification-and-limits:begin -->", 1)[0]
        .splitlines()
    ):
        match = PATTERN.match(line)
        if match is None:
            continue
        relative = _reader_target(root, (root / INDEX).parent, match.group(2))
        if relative is None or relative not in tracked or relative in seen:
            raise ValueError("Indexed result identities are invalid or repeated")
        if relative not in CLASSES and relative not in EVIDENCE_INDEX:
            raise ValueError("Indexed result identities changed; review catalog")
        seen.add(relative)
        sources[relative] = _digest(root / relative)
        entry = _unknown_account(
            relative,
            kind="declared_numerical_result"
            if relative in CLASSES
            else "source_evidence_account",
        )
        entry["index_label"] = match.group(1)
        if relative in EVIDENCE_INDEX:
            entry["evidence_scope"] = EVIDENCE_INDEX[relative]
            entry["precision_review"] = "evidence_reader_not_a_new_modeled_result_class"
            evidence.append(entry)
            continue
        entry["result_class"] = CLASSES[relative]
        if relative.endswith("/component-change/README.md"):
            sources[str(COMPONENT)] = _digest(root / COMPONENT)
            entry.update(
                precision_review="component_table_rounding_only",
                rounding="see precision-inventory.json; physical-boundary cases use exact rational feasibility",
                numerical_approximation="upstream numerical error unquantified",
                sampling_uncertainty="unavailable for the component summaries",
                scientific_uncertainty="unquantified",
                model_scenarios="unweighted cohort and omission sensitivities",
                dependency_and_correlation_assumptions="common endpoint/component rounding witnesses; no independent marginal-extrema combination",
            )
        elif relative in ACCOUNT_LIMITS:
            entry.update(ACCOUNT_LIMITS[relative])
            entry["precision_review"] = "documented_account_limits_only"
        elif relative == OBSERVED_PROFILE:
            entry.update(OBSERVED_PROFILE_LIMITS)
        _qualify_result(root, entry, sources)
        entries.append(entry)
    if seen != set(CLASSES) | set(EVIDENCE_INDEX):
        raise ValueError("Indexed result identities changed; review catalog")
    parent_targets: set[str] = set()
    body = (
        (root / POLLEN_INDEX)
        .read_text()
        .split("<!-- scientific-account-route:begin -->", 1)[0]
    )
    for target in re.findall(r"\[[^]]+\]\(([^)]+)\)", body):
        relative = _reader_target(root, (root / POLLEN_INDEX).parent, target)
        if relative is not None:
            if relative not in tracked:
                raise ValueError(
                    "Linked scientific reader is not a tracked publication source"
                )
            parent_targets.add(relative)
    patterns = (
        "reports/science/swedish*/**/README.md",
        "reports/science/pollen-reconstruction/swedish*/**/README.md",
        "docs/report/pollen-reconstruction/swedish*/**/README.md",
    )
    discovered = {
        p.relative_to(root).as_posix()
        for pattern in patterns
        for p in root.glob(pattern)
        if p.is_file() and p.relative_to(root).as_posix() in tracked
    }
    candidates = sorted(
        (discovered | parent_targets) - seen - {str(INDEX), str(POLLEN_INDEX)}
    )
    extra = []
    for path in candidates:
        sources[path] = _digest(root / path)
        entry = _unknown_account(
            path,
            kind="linked_source_account"
            if path in parent_targets
            else "unreviewed_publication_candidate",
        )
        entry["membership"] = (
            "maintained_pollen_reader_link"
            if path in parent_targets
            else "declared_related_path_discovery"
        )
        if path in ADDITIONAL_LIMITS:
            entry.update(ADDITIONAL_LIMITS[path])
            entry["precision_review"] = "documented_account_limits_only"
        if path == OBSERVED_PROFILE:
            entry.update(OBSERVED_PROFILE_LIMITS)
            entry["result_class"] = (
                "native-depth observed pollen and conditional historical endpoint accounting"
            )
        if entry["result_class"] is not None:
            _qualify_result(root, entry, sources)
        extra.append(entry)
    candidate = acceptance_error.candidate_account()
    numerical = precision_controls.numerical_controls()
    if any(_digest(root / path) != digest for path, digest in sources.items()):
        raise ValueError("Catalog source changed during inventory")
    return {
        "schema": "swedish-result-precision-catalog.v1",
        "source_sha256": sources,
        "scope": "Every direct target of the current Swedish results index and owned Markdown link in the maintained pollen reader, plus explicitly unreviewed related path candidates. Evidence readers are not counted as numerical result classes; no national publication or field-accuracy census is inferred.",
        "coverage": {
            "results_index_targets": len(seen),
            "declared_numerical_result_classes": len(entries)
            + sum(row["result_class"] is not None for row in extra),
            "indexed_numerical_result_classes": len(entries),
            "indexed_source_evidence_accounts": len(evidence),
            "pollen_parent_targets": len(parent_targets),
            "uncovered_pollen_parent_targets": sorted(
                parent_targets - seen - set(candidates)
            ),
        },
        "indexed_results": entries,
        "indexed_evidence_accounts": evidence,
        "additional_candidates": extra,
        "candidate_acceptance_rule": candidate,
        "numerical_controls": numerical,
        "limitation": "An unassessed term is not absent or zero. Numerical display witnesses do not replace missing scientific terms or validate an empirical three-source classifier.",
    }


def main() -> None:
    """Write the inventory or compare it to its retained source-bound record."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    root = args.repository.resolve()
    output = args.output.resolve()
    if not output.is_relative_to(root):
        raise ValueError("Output must be inside the repository")
    payload = json.dumps(build(root), indent=2, sort_keys=True) + "\n"
    if args.verify:
        if output.read_text() != payload:
            raise ValueError("Retained precision catalog differs from sources")
    else:
        if output.exists():
            raise ValueError("Output already exists")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(payload)


if __name__ == "__main__":
    main()
