---
title: LRA Engine Integration
audience: contributor
type: explanation
status: canonical
owner: bijux-pollenomics-docs
last_reviewed: 2026-11-14
---

# LRA engine integration

`bijux-pollenomics-lra` owns numerical REVEALS, analytical and optimized LOVE,
coupled reconstruction, exact-coordinate series and forward pollen deposition.
The canonical host owns source admission, chronology, taxa, experiment splits,
commands and product publication. The extension imports neither the host nor its
development toolkit. Its implementation is Python, NumPy and SciPy.

The supported Python facade is `bijux_pollenomics_lra.api`. Installed metadata
registers group `bijux_pollenomics.extensions`, name `lra`, target
`bijux_pollenomics_lra.api:extension_descriptor`. Loading checks installed identity
and compatibility; missing dependencies and incompatible implementations are
observable refusals. There is no standalone engine command or automatic fallback.

| Engine domain | Responsibility |
| --- | --- |
| `models` | Configuration, results, validated dimensions and errors |
| `dispersal` | Deposition factors and source-compatible LOESS curves |
| `reconstruction` | Regional/local equations, draws and forward observation model |
| `optimization` | Bounded solver, replay and convergence diagnostics |
| `workflows` | Stage composition and coordinate pairing |
| `provenance` | Input, backend and scientific content identity |
| `outputs` | Numerical serialization and byte checksums |
| `resources` | Versioned models, schemas and examples |

Tests mirror those responsibilities. Exact-source R tooling lives under
`tests/reference` and does not ship in the runtime wheel. The numerical core does
not write products. Result serialization is explicit; the host decides whether
an output is scientifically eligible for release.

The adopted calculations retain the explicitly named DISQOVER 0.9.14 source
profile. Source geometry conventions, analytical estimates outside physical
fractions, uncertainty omissions and optimizer failure are observable. A numeric
pairing coordinate is not a canonical source ID or an automatically inferred age.
Publication-specific multi-site aggregation requires its own verified profile.

Maintained analytical LOVE workflows use the declared cover assumption
`clip-and-renormalize`: set negative estimates to zero, then normalize surviving
cover to a fraction total of one (100 percent). For example, `[70, 35, -5]`
becomes `[70/105, 35/105, 0]`. Apply this separately to each draw before
summarizing; marginal quantiles and standard deviations are not renormalized.
Raw equation summaries, optional raw draws and raw outlier diagnostics remain
available in the saved numerical bundle. No positive mass means an explicit
failure; unsupported geometry remains missing rather than zero.

The request's source method profile identifies equations and geometry. The
bound engine compatibility mode `analytical-love-clip-and-renormalize` identifies
adjusted cover, with the assumption visible in reports and map method context.
Literal source replay requires `configuration.love.analytical_cover_policy` set
to `source-raw`; it remains available for historical/reference comparisons.
The optional field is also accepted by draw-fed LOVE requests. Clipping is a
modeling assumption, not proof of taxon absence, physical source admission or
ecological accuracy. Existing saved results keep their original assumptions.

Pollen and vegetation validation have different targets and scores. Holding every
target pollen sample out requires a spatial predictor and a forward observation
model; LOVE itself needs local pollen. Grouped folds and dependency closure guard
the training boundary. Synthetic recovery and R parity establish numerical
behavior; they do not establish ecological accuracy or qualified review.

`prepare_forward_inputs` constructs target-specific kernels and regional
deposition through the engine facade, without target pollen or a target count
total. Its corrected-matrix preparation profile is recorded separately from the
forward observation profile. The host retains the parameter, geometry, time and
training-source lineage; it never substitutes a training basin for target geometry.

Prepared forward inputs and returned forward results are immutable numerical
evidence. Their array attributes provide read-only views with independent
metadata; use an explicit `.copy()` for a mutable workspace. Direct preparation
requires matching taxon axes, contiguous ring bounds, compatible support and
deposition, and a supported declared profile. Direct result construction also
checks component and pollen-fraction consistency under the selected numerical
profile. The exact two-taxon profile admits separately rounded components only
when their binary64 rounding intervals are jointly consistent. These checks do
not authenticate the supplied source, kernel or scientific assumptions.

Hatch/VCS, the workspace lock, Make/tox, test discovery and CI govern the package.
Its GPL license and source attribution are package-owned. Repository license
synchronization must not replace them with the host's Apache license. The
release matrix builds the optional engine alongside the host. Publication checks
bind staged distributions to the release revision and require a same-revision
actual-R certificate. Matrix inclusion and local build evidence do not establish
scientific acceptance or authorize publication.

A bounded C++ objective experiment agreed numerically with Python and R but did
not meet its predefined performance thresholds against prepared NumPy. That
kernel remains Python. This finding does not establish that every possible
native optimization is unsuitable; further native adoption requires measured
benefit, binding safety and platform evidence through the same Python facade.

## Host boundary

The host facade is `bijux_pollenomics.analysis.lra.api`; its `inputs`, `engine`,
`execution` and `outputs` packages have distinct owners and mirrored unit tests.
The CLI delegates to the same service. `validate-lra-input` verifies a declared
request and installed configuration; `run-lra` executes it and publishes a new
local exploratory bundle. Neither command grants source or scientific approval.

For the distinct `lra-regional-draw-love-request.v1` contract, those same commands
call `validate_regional_draw_love_inputs` and `run_regional_draw_love_request`
in the supported host facade. Local measured counts remain local pollen;
regional input is an authenticated fraction-draw product with exact taxa, bin,
source membership and receipt binding. It is not a regional pollen sample. The
host input module `analysis.lra.inputs.regional_draw_love` owns these fields.
The [supported facade](../interfaces/api-surface.md#optional-landscape-reconstruction-facade)
and [CLI instructions](../interfaces/cli-surface.md#landscape-reconstruction)
describe the existing validation and execution boundaries. The installed engine must advertise
`lra.love.analytical.multisite-cover-draws.parameter-identity-v1`; the optional
extra's broad version range alone does not guarantee that capability. A verified
regional bundle records a versioned identity for ordered taxa, nominal PPE and
fall speed in metres per second. Draw-fed LOVE requires its effective nominal
parameters to match that identity; a legacy bundle without it is refused for
this operation. The identity is a declared correspondence check, not proof of
the source values or computation, empirical background, chronology or scientific
accuracy. It does not couple regional and local stochastic PPE realizations.

### Evidence files

Evidence paths are relative to `--input-root` and must identify ordinary files
through literal directory paths. Directory or file symlinks, hardlinks and special
files refuse validation. Large evidence files are hashed in bounded chunks against
their observed size and descriptor identity; unrelated sibling files are excluded.
Growth, truncation or substitution during that read refuses validation.

For a regional-draw LOVE request, the evidence selected by
`regional_draw_source.receipt_evidence_id` has a 1 MiB control-receipt limit.
Its SHA-256 and strict JSON fields are checked against the same captured bytes.
Those bytes remain authoritative for that validation operation if the path later
changes; a subsequent operation authenticates the file again. The receipt limit
applies to this control document, while large raw evidence retains streamed reads.
These custody checks establish input consistency alongside the existing taxon,
time-support and regional-cohort checks. Scientific source admission remains a
separate decision.

Analytical LOVE defaults to its source-compatible per-ring local sampling. An
opt-in `shared-local-repeat-v1` local-draw profile uses one local pollen and PPE
realization per repeat across every eligible ring, supporting like-for-like
radius contrasts. Explicit shared draws have repeat-by-taxon axes; explicit
ring-specific tensors remain available through the source per-ring profile.
The manifest records separate identities for the consumed local pollen and PPE
realizations, and retained sample archives include both arrays. Changing the
set of eligible rings does not change those local realizations for a fixed seed
and otherwise identical inputs. This profile does not share PPE realizations
with regional REVEALS and does not establish a joint uncertainty law, source
accuracy or scientific validation. The host requires an engine advertising the
shared-local-draw capability when the profile is selected.

Analytical LOVE can opt into `analytical_deposition_profile="finite-positive-v1"`
for evaluated rings. It refuses nonfinite, zero or negative local or regional
source-calculated deposition factors and refuses positive regional contributions
lost to zero or nonfinite correction arithmetic. The default preserves the
source-compatible profile; draw-fed LandClim admission retains its existing
factor checks. This selection is available through the direct engine API,
including paired engine runs; host selection is not established here. This
numerical guard does not establish a physical kernel, a
complete spatial partition, empirical accuracy or historical scientific approval.

The separate analytical profile `ordered-radial-partition-v1` interprets each
evaluated outer ring radius as the boundary between local and regional
peatland responses. Local rings must start at the basin shore, be contiguous,
and end at or before 100 km. It maps those radii to the source kernel's
method-specific argument convention: GPM peatland uses its diameter argument
directly, while the other peatland methods use half that argument. Local and
regional coefficients thus represent the intervals from the shore to the
outer radius and from that radius to 100 km. A zero-width regional interval
has a zero coefficient; nonempty intervals require finite positive factors.
The manifest records the represented intervals for each result. The default
and `finite-positive-v1` continue to use their historical source geometry.
This finite numerical convention does not validate the physical transport law,
land cover, integration error, or correspondence with a measured landscape.

Optimized LOVE offers the distinct `optimized_profile="ordered-radial-partition-v1"`.
It applies the same method-specific inner-radius convention to each supplied
ring, requires ordered rings contiguous from the declared shore, and retains
the ring-taxon and finite-support checks. Rings must end at or below 1,000 km,
before the compatibility kernel's larger-cutoff convention. In paired runs it requires a matched
radial-support contract and snapshot ownership. The resulting kernel matrix
and terrestrial fractions enter the optimized pollen calculation; the paired
manifest records each local and regional ring range. The source-compatible and
`ring-taxon-preserving` profiles retain their previous kernel arguments. A
declared scalar partition is conditional on its inputs and does not establish
geographic overlap, ecological validity or an integration-error bound.
The host profiles operate on parsed binary64 JSON numbers; they do not recover
decimal precision already lost when the request was decoded. Direct engine
calls refuse source diameters and ring boundaries that cannot be represented
exactly in binary64 before enforcing the partition.

LOVE can opt into `ring_identity_profile="ordered-ring-id-v1"`. This labels
result axes `ring_1`, `ring_2`, and so on in admitted input order and stores
all inner, outer and display-mean radii in metres in a ring geometry table.
Samples use the order of within_max_ring geometry rows; optimized kernel rows include
all input rings and optimizer diagnostics have a repeat/ring axis table. IDs
identify positions within this geometry, not universal identities across
reordered or changed inputs. The host checks the geometry and result axes when
reopening an opt-in product. Default source-compatible results retain their
historical mean-radius indices and schema. The labels do not validate the
physical suitability of the ring geometry.

Indexed numerical CSVs require distinct rendered index and data-column names.
For example, `ring_id` cannot also name a taxon in an ordered-ring output,
and `index` cannot name a taxon in a legacy-radius output. Multisite outputs
likewise reserve `bin_id` where it labels the bin axis and `draw_index` when
draw tables are present. Publication refuses a collision rather than renaming
the taxon; relevant readers also refuse ambiguous historical headers.

Direct paired and series LRA can opt into a `RadialSupportContract` on
`LRAConfig` for coupled optimized LOVE with snapshot ownership, so the checked
rings are the rings consumed by the numerical stages. Capture remains sequential,
not atomic against concurrent mutation. `matched-radii-v1` requires ordered,
contiguous scalar ring bounds from the declared local basin shore to the
REVEALS cutoff, including at least one remaining regional ring. A
`named-radii-comparison-v1` declaration allows gaps or overrun only with a
comparison identity and interpretation; the resulting provenance records each
interval, uncovered intervals and intervals beyond the cutoff. For each output
ring the provenance records inclusive index ranges for its local prefix and
regional remainder, because the partition changes as the evaluated ring expands. Bounds must be exactly representable as binary64. The caller supplies
local and regional origin and decision identities; these assertions do not
prove the different basin-centered geographic footprints coincide, that the
deposition support is physically complete, or that the result is scientifically
validated. Omission keeps the historical behavior. The exploratory host accepts
the same declaration in `configuration.radial_support_contract` for paired LRA
and series requests, requires an engine that advertises and implements it, and
uses snapshot ownership. Saved products are checked against the request's
declaration, ring geometry and local/regional partitions on reopening. These
checks retain the scalar-only limits above and do not establish geographic or
physical support.

The request records sample/site identities separately from exact numeric pairing
coordinates. All source age intervals remain typed BP support. An explicit
`declared_bin_stationarity` decision identifies common time bins containing the
full support of every paired sample; matching a numeric key alone cannot
establish chronological compatibility. This is a declared modeling assumption,
not a chronology review verdict. Included/excluded sample identities must be
disjoint and unique.

The legacy interval request and the point-REVEALS request use different
boundary rules. An interval in `age_support_bp` is closed and every component
must fit in the declared envelope, including its older endpoint. A point in
`age_points_bp` instead belongs to `younger_bp <= age < older_bp`.
Consequently, an interval singleton at the older endpoint can be admitted while
a point at the same value is refused. Equal envelope bounds are accepted for
interval support only when every interval is that singleton; no point can fit.
This compatibility behavior does not assert that a zero-duration stationarity
assumption is scientifically justified.

The explicit joint-realization profile uses positive-width, nonoverlapping
half-open allocation bins. Its modeled point must also belong to the original
closed source support; allocation does not turn that support into a uniform
distribution. Authenticated multisite regional draws have positive-width typed
BP bounds, and the draw-fed LOVE request must name the same bin and exactly
the same bounds. The legacy envelope, modeled allocation and source draw bin
therefore cannot be interchanged solely because they share endpoint values.

Standalone REVEALS retains numeric sample coordinates as output labels, not
inferred ages or source sample IDs. It refuses a known integer coordinate that
is not exactly representable as binary64 and distinct known source values that
collapse to the same binary64 output label. Source identity uses exact numeric
values, so mixing decimal text `"0.1"` with binary64 `0.1` is refused when they
would share a label. Custom numeric subclasses and opaque coordinate objects
are refused. Repeated identical coordinates are permitted; callers must maintain
independent sample identities where needed.
Ordinary numeric replay and the output table format are retained.

The default REVEALS draw precision reproduces DISQOVER's three-decimal
percentage rounding. `RevealsConfig(draw_precision="unrounded-v1")` instead
retains unrounded percentage draws and derives summaries from those same draws.
In coupled LRA, the percentage draws are converted to fractions for LOVE;
positive values lost in that conversion are refused. `retain_samples` controls
whether regional draws remain in the returned and written result after that
handoff. The host accepts this opt-in for coupled analytical LRA or series
under `method_profile="unrounded-reveals-analytical-v1"` and requires an engine
that advertises the corresponding capability. This improves numerical precision;
it does not establish source accuracy, empirical validity or scientific review.

Geometry records use metres and square metres, with explicit source references.
The optimized profile consumes terrestrial-to-ring area ratios; it needs
regional rings beyond the separately declared local `max_ring`. The analytical
profile does not apply partial terrestrial masks and refuses them. Arithmetic
checks do not independently verify source geometry. The optimized source
objective uses nominal PPE; its nested method manifest retains that source
limitation even when other stages draw PPE uncertainty.

For ring-taxon-preserving optimized LOVE, each supplied ring area must match the
circular annulus defined by its radii within a relative tolerance of `1e-8`.
Terrestrial area must be between zero and the supplied ring area, inclusive;
positive support that cannot be represented as a fraction is refused. This
arithmetic tolerance does not qualify rounded or uncertain source geometry.
Annuli whose area cannot be represented as a positive finite binary64 value are
also refused.
The DISQOVER source profile preserves its historical ratio and warning behavior
for replay, including ratios above one.

The ring-taxon-preserving optimized profile also refuses nonfinite or negative
source-computed deposition factors and zero factors for rings with positive
terrestrial support. Zero factors in rings with no terrestrial support remain
admissible. DISQOVER source replay retains its existing kernel behavior. This
guard identifies unsupported numerical inputs; it does not change the source
kernel geometry or establish physical accuracy or scientific validation.

Products retain source-file hashes, explicit omissions, numerical units, actual
installed engine identity, code/resource inventories, diagnostic files and
separate operational/scientific hashes. Source and code changes during a run
refuse publication. Before/after file inventories are mutation checks; they do
not attest Python objects already loaded in a long-lived process. Certification
uses fresh installed processes and pinned dependencies.

Product reopening and cache reuse belong to the host's output and execution
domains. `read_lra_product` checks the complete file inventory, request and
scientific identity graph, rejecting incomplete bundles, symlinks, unexpected
files and changed numerical bytes. An independently retained manifest digest
can identify an expected bundle; internal consistency alone does not establish
authorship or scientific approval.

For a series, the default seeded stream allocation follows input row position
for historical replay. Before running any child, seeded positional series now
refuse repeated regional or local stage-seed identifiers; collision-free streams
keep their historical derivation, and retained products are not rewritten. This
check does not establish statistical independence. Runs without a parent seed
retain independently configured stage seeds and are outside this check. A host
request may opt into
`configuration.series_seed_profile: coordinate-rational-sha256-v1`; the public
Python `run_lra_series` entry point accepts the same `series_seed_profile`
keyword. The profile derives each paired run's entropy from the parent seed and
exact admitted numeric pairing identity, so row permutations and unrelated
coordinate insertions do not change that run's streams. The engine refuses a
derived downstream stage-seed collision before running any child. The pairing
key is not, by itself, evidence of chronology or scientific comparability. The
host requires an engine advertising the coordinate-seed capability when the
profile is selected; older engines retain the default positional path.

The Python `run_lra_series` API also accepts an optional `coordinate_contract`
constructed from `SeriesCoordinateContract` and two `SeriesCoordinateAxis`
values. It admits age in `year` or depth in `m` or `cm`, with exact, matching
caller-defined reference and support identities and a nonempty pairing decision
identity. All four axis fields must match: the engine does not convert units,
infer chronologies or establish sample correspondence. The admitted declaration
is recorded in the series manifest; it is a caller assertion,
not validation of the source or scientific truth. The default remains the
legacy numeric-only pairing contract and preserves historical replay identity.
The same pairing behavior can be selected and recorded explicitly with
`coordinate_contract="numeric-only-v1"`.
The host's separately validated numeric keys remain opaque; its request retains
its own temporal-bin decision and typed age support.


Saved primary tables must agree with the request's taxa, numeric coordinates,
ring support, method and declared result units. Numeric fields reject malformed
or nonfinite values; source-defined empty SD/local-statistic cells remain missing.
Binary Monte Carlo arrays are byte-verified, without claiming a fresh numerical
recomputation. A final inventory check detects changes during reopening; returned
paths are not a promise that another process cannot subsequently change the files.

`run_lra_cached` revalidates source evidence and numerical configuration on every
call. The key includes the complete request, installed engine identity, host and
engine code/resources, Python/platform and dependency versions, and declared
numerical thread environment. Parameter, source-identity or implementation
changes select a different entry. A cache hit verifies the saved product before
returning it. Corrupt entries refuse without replacement; simultaneous writers
receive `lra_cache_busy` without polling. A versioned lock marker remains in the
cache after its advisory lock is released; it is not itself evidence of an active
writer. Cooperating processes on the same host require a local filesystem with
reliable advisory locking. A stopped process releases its held lock, while any
staging evidence remains for review. Unknown or legacy lock files are refused and
never automatically removed. Older implementations see even an idle persistent
marker as busy; use aligned versions or separate cache roots when mixing versions.
No coordination with processes that ignore advisory locks, or on network
filesystems with unsupported semantics, is claimed.

Directory publication requires an atomic no-replace operation on the destination
filesystem. The Linux and macOS paths use their native exclusive-rename
primitives; Windows uses its nonreplacing rename behavior. Unsupported systems
or filesystems refuse publication instead of falling back to a racy existence
check. Failed staging directories remain available for diagnosis. Local macOS
execution evidence does not certify the other operating systems.

The primitive contracts are documented by the
[Linux rename manual](https://www.man7.org/linux/man-pages/man2/renameat2.2.html)
and [Apple's rename flag definitions](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/sys/stdio.h).

## Source admission and experiment ownership

`analysis.lra.materialization` owns the source-to-request boundary. Its Neotoma
admission audit retains exact source cells, count units, chronology alternatives,
conflicts and per-sample refusals. Necessary numeric count eligibility does not
authorize taxon grouping, PPE, chronology or basin geometry. Source audits remain
separate products until those scientific requirements have actual evidence.

Native Neotoma point-age membership compares each JSON age's exact decimal
value against the canonical JSON decimal spelling of the request bin boundaries, including the
younger boundary and excluding the older boundary. This prevents a decimal
just outside a bin from entering it through binary floating-point rounding. A
native point just inside the older edge can still be refused when its represented
request value rounds to that excluded edge. The check binds the retained source bytes; it does not qualify acquisition,
chronology uncertainty or physical accuracy.

The SEAD source-admission audit is available through
`analysis.lra.materialization.sead.audit_sead_lra_source`. It consumes caller-pinned
full-evidence acquisition identities, the existing normalized bundle and its
country-boundary authority. The source-owned normalizer is replayed against every
logical document before audit rows are emitted. Observation records retain native
values, units, source taxonomy, elements, dataset methods and dimensions; chronology
claims remain unselected at their original analysis entity. Numeric integer
compatibility, an explicit source absolute-element-count declaration and an observed
Palynology method link are reported separately. None constitutes approved pollen
grain counts. The output is a hash-bound audit with zero scientific admissions,
without importing or running the numerical engine.
`AdmissionReport.available_samples` and `selected_samples` count unique
entity-linked physical samples in this all-source audit; the manifest separately
accounts for analysis entities, observation-bearing entities, the complete raw
physical-sample denominator and samples without analysis entities. All61source-table
row counts remain explicit, including empty tables.

The private `analysis.lra.materialization.requests` facade projects explicitly
declared synthetic Neotoma fixtures into the existing `lra-request.v1` contract.
It requires synthetic origin and country inputs bound in the raw receipts, replays
the existing source normalizer across all normalized surfaces and reconciliation,
and binds every selected count cell and chronology claim to its source records. It
preserves zero, refuses missing or incompatible values and incomplete
denominators, retains the original evidence, and publishes through the shared no-
replace filesystem primitive. Request projection does not import the optional
numerical engine. Real or unspecified source provenance is refused; this facility
supplies no qualified taxonomy, chronology, PPE, geometry or empirical
reconstruction approval.

The shared `analysis.classification.events.assess_classification_eligibility`
service checks reviewed source/taxon membership without requiring positive pollen
detection. Zero, null and absent measurements remain distinct. This review
projection does not admit counts, chronology or an LRA run. Its current pinned
authority is Neotoma-specific and contains zero accepted mappings; the API cannot
create scientific approval or extend that authority to another source.

`analysis.lra_validation.experiments` owns training-fold reconstruction and
subsequent observation scoring. Its first profile is explicitly synthetic:
`prepare_experiment_predictions` runs the existing batch/cache service, reopens
training products, applies a named baseline and prepares target-specific forward
geometry. The regional anchor retains its full training ancestry and is separately
identified from local predictor sites. Both inversion and forward grids declare
the same physical basin and selected outer support radius.

Prediction publication precedes `score_experiment_predictions`, which accepts a
separate outcome inventory and records attempted outcome access. Every requested
fold, baseline and target receives a score or explicit failure/exclusion result.
Changing held-out pollen cannot affect that site's training fit or frozen
prediction. Vegetation and pollen are scored separately; training mean, nearest
site and inverse-distance-squared are named baselines. Their deterministic
predictions have no predictive intervals, and overlapping-fold scores do not
constitute independent fixed-model evaluation units. The synthetic profile does
not admit final evaluation or empirical source observations.

Held-out extraction accepts the legacy mean-radius axis or the declared ordered
ring IDs. For ordered results it checks the complete saved geometry against the
request before selecting the ring at the requested outer support radius. Target
and anchor observations must use the same admitted calendar or calibrated BP
code; uncalibrated radiocarbon ages are not converted implicitly.

The host CLI exposes the same two phases. Set the existing batch service's
numerical thread controls, prepare the declared synthetic experiment, and retain
its reported `manifest_sha256` before scoring:

```bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
bijux-pollenomics prepare-lra-experiment experiment.json \
  --input-root inputs --cache-root cache --output predictions --max-workers 1
bijux-pollenomics score-lra-experiment predictions \
  --expected-manifest-sha256 "$prediction_manifest_sha256" \
  --outcome-root outcomes --outcome-inventory outcomes/inventory.json \
  --output scores
```

Preparation dispatches the explicit request `profile`: synthetic withheld-site
baselines, source-observation withheld-site baselines, fitted spatial prediction,
or local-pollen assimilation. Local-pollen scoring accepts the separate
vegetation-only outcome inventory; its pollen comparison remains an in-sample
diagnostic. All profiles report the requested prediction count and retain their
own target roles.

The scoring command verifies the expected prediction identity before opening the
outcome inventory. Both commands emit JSON identifying the saved product and its
accounting. Preparation exits `0` when every requested prediction was generated,
`2` for a refusal or partial result, and `130` for an accounted-for interruption.
Scoring exits `2` if any requested score is missing, refused or excluded. A zero
exit reports operational success; `scientific_acceptance` remains
`not_evaluated`. The original prediction and separate score products retain all
requested denominators and target-specific results.

The exploratory `source-observations-withheld-site-baselines-v1` profile requires
`request_template.data_kind: source_observations` and raw observation files with
the same declared data kind. It uses the same train-only grouped folds and
source-byte checks as the synthetic baselines. The separate scoring inventory
uses `schema_version: lra-source-pollen-outcomes.v1` and
`data_kind: source_observations`; each record reference must point to the exact
raw file and SHA-256 recorded in the prediction catalogue. Scoring opens those
counts after prediction authentication and emits only held-out pollen scores.
Predicted vegetation is not measured vegetation accuracy. Source identity,
chronology, basin geometry, taxa, parameters and permissions still need an
eligible cohort; this software profile does not grant source or release approval.

`prepare_local_pollen_predictions` adds the distinct synthetic
local-pollen-available profile. It runs actual paired regional REVEALS and target
analytical LOVE, retaining the regional anchor and explicitly observed target
pollen channel in their original outer fold. Independent vegetation outcomes are
opened only during the separate scoring phase. Its predicted pollen is an
in-sample diagnostic against the assimilated counts and is explicitly ineligible
for held-out pollen acceptance. This method is not a renamed spatial baseline.

Deterministic validation experiment templates cannot supply joint PPE draws,
regional or local pollen draws, or their draw contracts. Those inputs would
compete with the experiment's declared parameters and per-fold pollen sources.
The restriction also applies when reopening experiment products; a retained
product with such a template is refused. Separate paired LRA workflows can still
use explicitly declared draws under their own contracts.

Baseline, local-pollen and fitted preparation reverify their consumed pollen,
geometry and template evidence immediately before publication. A changed source
refuses publication; unused pollen and outcome files remain outside that check.
Interrupted batches retain explicit incomplete rows and support cache-based
resume. The local profile currently produces point predictions, with uncertainty
and empirical acceptance remaining separate requirements.

The separate `analysis.lra_validation.spatial.fit_spatial_model` facade fits
`clr-wgs84-rbf-ridge-v1`: centred log-ratio vegetation fractions regressed on
radial basis features centred only at declared training sites. It reuses the
host's unrounded WGS84 distances. Lengthscale, ridge penalty and matched-support
identity are required declarations. All training fractions must be positive;
zeros refuse without an invented replacement rule. The numerical least-squares
backend is loaded only when fitting, through the optional NumPy dependency.

The [CLR definition](https://scikit.bio/docs/latest/generated/skbio.stats.composition.clr.html)
and [ridge objective](https://scikit-learn.org/1.8/modules/generated/sklearn.linear_model.Ridge.html)
define its transformation and fitted objective. This is an exploratory geographic
model choice, not evidence that the model is ecologically accurate. It has an
unpenalized intercept, one equally weighted composition per predictor group,
and explicit solver diagnostics. The basis features do not assume a geographic
covariance kernel. Every fitted coefficient, centre, parameter and denominator
is bound to the model digest. Target coordinates are supplied after fitting;
target observations are not accepted. The profile produces point predictions,
with uncertainty, parameter selection and final evaluation left to separately
governed experiment stages. The current baseline experiment runner does not
silently substitute this fitted model for any named baseline.

The `lra-spatial-linear-identifiability.v2` diagnostic reports numerical support
of the represented training features using orthonormal Helmert contrasts. Its
unpenalized rank has at most one fewer dimension than the number of training
sites; the separately reported ridge-augmented rank describes the regularized
solve. Singular values belong to the contrast matrix and omit the structurally
zero centered direction. The diagnostic recomputes an affine center from the
represented features, whereas the fitted predictor uses its recorded rounded
feature mean. Its floating-point rank and row-span tolerances are heuristics,
not certified error bounds, geographical validation or evidence of ecological
identifiability.

`TrainingAdmission` records an explicit whole-group subpartition of an original
outer fold. It binds each physical group's complete record membership, admitted
and excluded training records, and the declared selection criterion. Excluded
training observations cannot re-enter through external dependencies; they do not
become test observations. A fitted model with this admission uses a distinct v2
manifest, while the default all-training model retains its existing identity.

Shared support separation subtracts both footprints and coordinate uncertainties
from the represented WGS84 distance using exact rational arithmetic, rounding
the nonnegative result downward to binary64. Endpoint order is canonical.
The bound covers arithmetic after the geodesic result; it does not bound the
WGS84 implementation’s numerical or geographic-model error. The same arithmetic
serves experiment buffering and final evaluation, and can change decisions at a
previous rounding boundary. The experiment must retain and validate its actual
selection evidence.

`analysis.lra_validation.temporal.admit_forward_time_training` evaluates explicitly
declared synthetic calendar supports on the BP1950 axis. Every source/target
interval-component pair must establish positive order, satisfy the declared
embargo and stay within the maximum lead. Admission compares exact binary64
endpoint ratios; rounded reported differences never decide a boundary.

The temporal receipt preserves the original fold, whole physical-site groups,
missing support and required regional-source exclusions. If any alias fails,
its entire group is excluded. Missing required regional support leaves otherwise
eligible groups visible but supplies no usable training admission. Consumers must
still validate their quantitative dependency closure with `assert_training_inputs`.
This component reads no pollen or vegetation outcomes and performs no prediction,
chronology conversion, review authentication or uncertainty propagation.

`prepare_fitted_spatial_predictions` connects training-only regional REVEALS and
local LOVE products to the explicit CLR spatial model, followed by target-specific
forward pollen deposition. Its synthetic singleton folds withhold both target
observations. Prediction products retain training products, regional ancestry,
geometry, fitted state and separate vegetation/pollen fractions.

The current grouped-outer producer has a versioned paired payload. Before fitting
the spatial model it freezes a distinct training-mean model over the same exact
original-fold reconstructions, then projects both methods through the governed
target forward model. Reconstruction failure applies to both methods, while a
spatial-fit refusal can coexist with a successful baseline. Every fold/method is
predicted, refused or part of the deterministic interrupted `not_run` suffix.
The strict reader recomputes the baseline mean and complete input closure and
keeps its `admitted_reconstruction_training_mean` identity separate from the
fitted model. Historical fitted-only products retain their legacy reader branch;
the paired schema never accepts an arbitrary method subset.

`prepare_spatial_block_predictions` uses a separate declared spatial-block profile.
It preserves the original physical-site groups, excludes training groups using
unrounded footprint separation, selects an admitted regional anchor and fits one
model for each held-out block. Each target then receives its own spatial prediction
and forward pollen calculation. The same admitted reconstruction set also freezes
an independent training-mean vegetation baseline and projects it through the
governed target-specific forward model. All target pollen remains withheld.

Saved block products retain the complete experiment catalogue, admission
decisions, the fitted state when available, and a separately identified baseline
model. A fitted-model refusal can leave the already frozen baseline usable; a
baseline target refusal does not discard its fitted counterpart. The reader
regenerates the declared folds and verifies source, support, model and target
identities before scoring. Every fold/record/method key is exactly predicted,
refused or not run, with separate counters for the latter two states. Score pairs
include the target record identity, so sibling targets in one block cannot reuse
one another's training-mean score. Successfully consumed inputs remain subject to
final hash checks even when later reconstruction fails; this lifecycle rule also
applies to singleton fitted and local-pollen experiments.

The retained reader recomputes baseline vegetation arithmetic and authenticates
its admitted reconstruction lineage. Forward pollen bytes remain protected by the
caller-pinned product manifest rather than replaying a potentially different
optional engine after publication. This boundary does not supply uncertainty,
empirical accuracy or scientific acceptance.

`adapt_authenticated_spatial_block_local_vegetation_rows` joins the strict
spatial-block local-pollen reader to that paired training-mean product before any
vegetation outcome is accepted. It requires the same complete fold universe,
block admissions, target group/bin/taxon denominator, geometry and per-target
training admission. The analytical LOVE row receives its own target-specific
`local_pollen_assimilation` source identity and explicit observed-pollen channel;
it is never relabelled as a fitted spatial model. Its training-mean comparator is
authenticated from the separate block product and cannot carry target pollen or a
fitted-model alias. Predicted rows are frozen with the generic v2 envelope, while
parent refusals/not-run states remain failures without invented values.

This adapter supplies only the outcome-free spatial-block
`local_pollen_available` vegetation pair. No governed predictive-observation
interval for local vegetation exists, so the cell remains ineligible for final
coverage acceptance. The adapter does not bind a release receipt, open vegetation
truth, establish first-access timing, approve a threshold or grant scientific
review. The grouped-local vegetation adapter and the factory-only six-cell
release product remain separate boundaries.

`adapt_authenticated_spatial_block_withheld_vegetation_rows` performs the paired
point-row projection for the spatial-block all-target-withheld vegetation cell.
It reopens the caller-pinned product, requires the exact frozen fold and complete
fitted/training-mean terminal universe, checks target group, bin and taxa, and
preserves refused/not-run parents as value-free failures. Successful rows carry
the producer-authenticated fitted or admitted-training-mean identity and remain
free of target pollen and vegetation outcomes. No governed vegetation predictive
interval exists, so this adapter also cannot establish empirical coverage or
release acceptance.

`adapt_authenticated_spatial_block_withheld_pollen_rows` builds the matching
complete pollen point-row universe and sends it through one batch authentication
of the caller-pinned conditional-observation product. Both the fitted method and
training-mean baseline receive producer-authenticated v2 source identities and
predictive-observation intervals. Parent prediction refusals remain value-free
failures. A successfully predicted parent without a generated interval refuses
the whole ledger rather than silently shrinking its uncertainty denominator.
These conditional intervals propagate declared counting uncertainty only;
empirical coverage, first-access timing and scientific acceptance remain false.

These spatial experiments remain synthetic and exploratory. Joint model
uncertainty requires separate profiles and evidence.

`read_withheld_predictions` authenticates a caller-pinned saved baseline, legacy
fitted-only or versioned paired grouped-outer product before outcome access. It
rechecks original folds, the exact method/terminal universe, training lineage,
forward dimensions and exploratory status, and returns independently owned data.
Reading and scoring retained products work without installing the numerical
engine. These consistency checks establish neither external authorship nor
scientific acceptance; numerical reproduction is separate evidence.

`adapt_authenticated_grouped_withheld_vegetation_rows` joins the paired
grouped-outer product to the exact frozen evaluation scope. It authenticates the
two-method terminal denominator, singleton target ownership, support, taxa and
the complete training/external dependency closure. Successful fitted and
training-mean rows receive distinct source identities; refused and interrupted
parents remain value-free. This is an outcome-free point ledger and supplies no
vegetation uncertainty or accuracy claim.

`adapt_authenticated_grouped_withheld_pollen_rows` builds the corresponding
pollen point ledger and authenticates the complete conditional-observation
denominator once. Every successful parent must have its generated interval;
authenticated parent failures remain value-free and cannot shrink the ledger.
The intervals propagate only the declared pollen counting process and do not
establish empirical coverage, preregistration timing or scientific acceptance.

`read_local_pollen_predictions`, exported from both experiment facades,
authenticates grouped-local request bytes, raw batch operations, numerical
products and exact fold terminals. Operational failures and unobserved items are
published as scientific refusals unless a genuine interruption starts the
deterministic `not_run` suffix. Raw status and error evidence remain bound to each
attempted failure; a post-completion projection refusal is recorded separately
from the completed numerical batch item.

`adapt_authenticated_grouped_local_vegetation_rows` joins that strict local
product with the independently retained grouped training-mean comparator. It
requires singleton target ownership, the exact fold/bin/taxon/geometry/support
universe, target-specific observed-pollen bytes and the complete causal input
closure. The comparator must declare the exact pollen-free training and external
lineage admitted by the frozen scope. Either parent may retain an independent
refused or interrupted terminal without inventing a prediction or source. The
successful pair uses distinct authenticated local-assimilation and training-mean
source identities and the generic v2 prediction envelope.

This completes the six outcome-free protocol/cell adapter paths, not a release
evaluation product. Callers still cannot treat an assembled row tuple as release
evidence; a governed factory must bind the six adapter outputs and their reopened
product identities before any separately authenticated observation join. The
grouped-local cell has no vegetation predictive-observation interval, outcome,
threshold, historical first-access proof or scientific approval.

`build_six_cell_prediction_product` is that engineering factory boundary. It
accepts only the two typed release protocols, their factory-minted release
admission and fixed-schema path/digest locators. It dispatches the six adapters
itself; callers cannot supply rows, manifest mappings, observations or adapter
callbacks. Only after every governed reader has reopened and authenticated the
retained local, withheld and conditional-uncertainty products does the factory
record those product identities. It then requires the exact protocol, cell,
fold, record, method and terminal denominator and reopens every successful v2
prediction envelope.

The resulting private-constructor `SixCellPredictionProduct` stores a canonical
receipt and immutable outcome-free rows. Reopening the typed product regenerates
release admission and repeats the row, source, taxa, interval and claim-boundary
checks. This does not score outcomes: independent observation attachment remains
a separate governed producer, and caller-built row tuples remain outside this
release-product boundary. The receipt explicitly records that empirical
evaluation and scientific acceptance were not performed.

For authenticated conditional pollen intervals, a policy names the protocol's
interval profile and uncertainty manifest, while each row also retains its own
engine-result digest. Ledger-bound v2 receipts retain the exact uncertainty
manifest and withheld-prediction manifest bytes for each protocol. Reopening
verifies their caller-pinned hashes and checks each row's parent identity,
failure reason, result and bounds against its retained entries.
Both protocols must use ledger-bound profiles for a v2 product; historical v1
products with exact interval profile identities remain supported. The embedded
manifests increase receipt size and bind declarations to bytes; they do not
authenticate the scientific truth of those declarations.

New grouped and spatial-block training-mean models use their v2 model schema:
they average the exact values represented by their binary64 inputs and round
each result once. The reader retains the original v1 arithmetic for v1 models.
An old v1 product whose producer and reader summed in different orders can
still be refused; its missing original order is not reconstructed.

`build_observation_access_plan` derives the next, still value-free boundary from
that complete prediction product. It removes the model dimension so each
protocol/cell/fold/record outcome will later be shared identically by the model
and its baseline, binds separate typed locators for independent measured
vegetation and held-out pollen counts, and records only mismatch guards and
reader/reference identities. Building the plan never opens, stats or hashes an
outcome path.

`start_outcome_access` reopens the plan, revalidates both policies at its
internally captured UTC instant and requires every successful prediction to have
frozen strictly earlier. It then exclusively publishes and fsyncs a canonical
start receipt before returning. That receipt contains no outcome reads or
values, refuses overwrite, and explicitly says it authenticates this process
ordering—not historical human non-access. HYDE, ESSD and reconstruction output
remain ineligible as independent measured vegetation; actual source products,
observation joins, scoring and qualified review are separate downstream gates.

`read_observation_source_products` implements the next engineering gate. It
accepts only that durable start receipt, reads the fixed measured-vegetation and
held-out-pollen locators in order, verifies their exact bytes and governed reader
identity, and publishes either a canonical completion receipt or a canonical
failure receipt. Its two typed products retain complete available, missing and
refused denominators; source snapshot/member, rights, reviewed-mapping and
normalization identities; exact ownership and support; vegetation fractions or
nulls; and nonnegative integer pollen counts, effort and all-zero status. Reopen
replays those fields from embedded canonical source bytes without reopening an
outcome path. Within each declared source member, a native sample and row pair
may occur in only one source unit, including missing and refused units. A single
unit may serve the same observation in multiple protocols. Reopening an older
completion with repeated native keys now refuses it. An unconsumed access plan
that pins an earlier reader-code hash must be recreated for the changed reader.
These declarations are byte-bound, not independent authentication
of a provider, rights holder or scientific reviewer.

`build_authenticated_observation_product` accepts only a successful typed source
completion. It rederives the model-free access assignments and retains the exact
source-unit envelopes. `build_observed_six_cell_product` then expands each
assignment over the already frozen model/baseline pair. Prediction failures stay
prediction failures; missing or refused observations remain a separate source
terminal and do not rewrite prediction bytes. Available observations attach the
same values, support and provenance identity to both comparison methods.

`evaluate_observed_six_cell_product` is the release-oriented scoring entry point.
It rejects a raw tuple, mapping or lazy iterable before row access, reopens the
joined product, and evaluates grouped-outer and spatial-block protocols under
their own policy and scope. The result binds every prediction, access, source,
observation and protocol parent while retaining missing and refused source
statuses separately. `evaluate_final` remains the generic compatibility scorer;
its result alone is not release-product evidence. Neither entry point verifies
reviewer authenticity, grants scientific approval or supplies missing reviewed
thresholds and real admitted observations.

Corrected evaluation results use v4 for the legacy fitted-model representation
and v5 for typed source models. They record prediction defects independently of
observation availability and apply the two budgets separately. The release
result uses observed-product v2 and preserves missing or refused source status
alongside an explicit prediction failure. Its reader also replays observed v1
using the original scoring rules; those historical bytes retain their original
accounting and are not upgraded to the corrected result.

`bijux_pollenomics_lra.sample_pollen_observations` supplies a separate conditional
observation model. It accepts predicted pollen fractions, declared counting
effort, seed, nominal coverage and the host's prediction/effort evidence hashes.
The host must freeze those declarations before observation access; the numerical
function cannot authenticate their origin. It accepts no target count vector.

Joint multinomial draws retain their draw IDs, taxon dependence and total effort.
The result binds nominal and effective probabilities, the explicit binary64
closure operation, numerical backend and dependency versions. Independent
returned dictionaries cannot mutate its canonical result. The sampler uses
[NumPy's Generator.multinomial](https://numpy.org/doc/stable/reference/random/generated/numpy.random.Generator.multinomial.html).
Internal sequential subtraction remains subject to floating-point rounding.
The binary64 closure refuses a probability of one alongside another positive
probability: such a declaration cannot give both the sampler and its binomial
intervals the same endpoint support. A genuinely certain taxon with all other
probabilities zero remains supported.

The source-compatible pollen count sampler preserves ordinary admitted seeded
sequences and the historical near-integer total rule. It refuses a trailing
zero when the sampler's residual could assign that category positive mass.
For percentage-valued REVEALS draws, a near-integer source total below its
rounded trial count is refused before sampling because the historical
source denominator could produce values above 100%. This does not change the
admitted count-only draw rule or claim new R-source parity.

Binomial marginal predictive bounds condition on fixed probabilities and effort.
For effort at most 256, exact rational CDF checks resolve discrete probability
ties in the provider's returned quantiles. Larger supports use
[SciPy's binomial CDF and quantiles](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.binom.html)
with an explicitly recorded numerical boundary check; ambiguous endpoints refuse.
Discrete marginal coverage may exceed nominal coverage. Simultaneous coverage,
empirical calibration and R-source parity are not claimed. These bounds omit
spatial fitting, PPE, chronology, geometry, reconstruction and overdispersion
uncertainty, and do not provide vegetation prediction intervals. The experiment
runner still requires a separately governed integration of those uncertainties.

`analysis.lra_validation.observation_uncertainty` attaches this conditional
sampler to an authenticated synthetic singleton-fold baseline or fitted product.
An immutable `ObservationUncertaintyPlan` pins the parent and declares effort,
seed, taxa and counting-design evidence for every requested fold/method unit,
including failed predictions. Generation accepts no outcome inventory. Joint draw
cells are bounded globally, and source, parent and implementation identities are
rechecked before publication.

`score_pollen_observation_coverage` separately consumes the pinned prediction,
uncertainty and existing score products. Observed counts must have the same taxa,
bin and exact predeclared total; a mismatch is an explicit coverage refusal.
Every requested unit remains counted. Results are per-taxon conditional marginal
coverage, with neither simultaneous coverage nor independent-site sampling
claimed. A supplied timing declaration cannot authenticate historical
preregistration. The numerical engine is required to validate retained draws;
no new simulation is run during coverage scoring. Local-pollen diagnostics,
latent vegetation intervals and scientific final-policy admission remain outside
this profile.

The CLI exposes conditional sampling and coverage as separate saved phases.
Serialize the independently declared plan with `ObservationUncertaintyPlan.as_dict()`;
its parent prediction and counting-design evidence hashes are required inputs.

```bash
bijux-pollenomics prepare-lra-observation-uncertainty predictions \
  --plan counting-plan.json --evidence-root counting-designs --output uncertainty
bijux-pollenomics score-lra-observation-coverage predictions \
  --uncertainty uncertainty --scores scores \
  --expected-uncertainty-sha256 "$uncertainty_manifest_sha256" \
  --expected-scores-sha256 "$scores_manifest_sha256" --output coverage
```

Generation reports every requested unit and its status, returning `130` for an
accounted-for interruption and `2` for refusals or partial results. Coverage
returns `2` when any requested unit is refused, including counting-effort mismatch.
Both commands emit exploratory JSON; successful execution grants no scientific
acceptance. Base installations support help and input refusals, while actual
sampling and retained-draw validation require the numerical extra.

`analysis.lra_validation.evaluation.api` evaluates a complete, separately
frozen observation ledger against an explicit v2 policy. The policy supplies
reviewed reference identities, per-target thresholds, independent site/block
minimums, permitted exclusions and predictive-coverage requirements. This API
supplies no thresholds or scientific approval. Its receipt distinguishes passing
engineering criteria from authenticating the declared review.

Every baseline/model pair must share its observation, taxon denominator and
geographic/temporal support. Errors are averaged equally within independent site
groups and then across groups; failures and exclusions retain their requested
denominators. Unrounded WGS84 separation accounts for footprint radii and
coordinate uncertainty, including regional source support. Exact support
matching includes coordinates and uncertainty, even when footprint hashes agree.

The shared channel guard preserves the original outer fold. Local pollen requires
explicitly pinned target pollen channels; held-out vegetation, other target
pollen and actual dependencies on held-out record owners remain forbidden.
Ownership metadata is distinct from a quantitative dependency edge. The host
must verify the declared channel bytes; an identity catalogue alone is not source
authentication.

Conditional site/block bootstrap summaries require one fixed fitted model and a
complete external evaluation cohort. They preserve paired comparisons and equal
group weighting with unequal block sizes. They cannot treat overlapping
cross-validation fits as independent models or replace predictive observation
intervals. Synthetic policy examples demonstrate these controls without claiming
reviewed vegetation references or empirical reconstruction accuracy.

The `prepare-lra-experiment` command also dispatches the
`synthetic-spatial-block-fitted-v1` profile through the same governed lifecycle.
Its operational exit status preserves complete, partial and interrupted
accounting. `score-lra-experiment` verifies the saved prediction identity before
opening outcome labels and reports vegetation and pollen as separate score rows.
These synthetic experiments do not establish empirical accuracy.

Saved baseline and fitted experiments are reopened against the complete declared
site catalogue, original folds, template, and retained batch request bodies.
Source hashes and PPE declarations must agree with consumed training requests
and the target forward calculation. Changed metadata cannot acquire scientific
authority merely by receiving a new file hash. Valid historical products retain
their recorded fields; omitted historical declarations are not manufactured.
The separate `analysis.lra_validation.temporal.persistence` API implements the
synthetic forward-time persistence profile. It reconstructs admitted older
training sites, fits their spatial model, and explicitly transports the predicted
vegetation unchanged to one younger held-out target before forward pollen
calculation. No target pollen or younger observations enter generation. This is
a declared persistence assumption, not a fitted model of vegetation change.

The existing `prepare-lra-experiment` command dispatches the temporal profile,
and `score-lra-experiment` authenticates its retained prediction semantics before
opening the outcome inventory. Exit codes preserve complete, refused and
interrupted accounting; temporal scores keep both target denominators.

Temporal products retain full chronology/geometry admission, older fitted state,
transport assumptions and original batch requests. Reading joins request bodies,
source references, ordered items, batch summaries and fitted identities. Missing
pre-attempt or interrupted receipts retain their actual failure state. A later
post-batch interruption remains distinct from an interrupted numerical batch.

Separate scoring checks the younger observation support and reports vegetation
and pollen errors independently, including failed-target denominators. Constant
synthetic vegetation is reproduced in the demonstrated profile; changed younger
vegetation exposes the persistence assumption's error. These tests establish
workflow behavior, not LANDCLIM/Neotoma accuracy, qualified scientific review,
final acceptance thresholds or joint model/PPE/chronology uncertainty.

## Count-conditioned pollen deviance

The pollen scorer conditions on the exact integer count total, up to
`2**53`, and uses the represented predicted fractions without renormalizing
them. It encloses the natural-log likelihood ratio with directed decimal
bounds and returns a binary64 value only when both endpoints round to that
value. If the precision budget is exhausted, the scorer reports a precision
refusal. An observed zero contributes no term. Positive count at zero
predicted probability retains the existing explicit impossibility flag.

New experiment score products identify the bounded decimal profile. A retained
score product without this declaration uses the original log-difference
profile when reopened. This preserves saved scores without selecting the
historical arithmetic for new pollen deviance evaluations.

## Retained score review

`analysis.lra_validation.evaluation.api` exports
`read_scored_experiment_evidence` and `audit_scored_evaluation_readiness` for
reopening saved synthetic baseline, fitted, local-pollen, spatial-block and
forward-time experiments. Supply the independently retained manifest digests of
both the prediction and score products:

```python
from pathlib import Path

from bijux_pollenomics.analysis.lra_validation.evaluation.api import (
    audit_scored_evaluation_readiness,
    read_scored_experiment_evidence,
)

evidence = read_scored_experiment_evidence(
    Path("predictions"),
    expected_prediction_manifest_sha256=prediction_manifest_sha256,
    scores=Path("scores"),
    expected_scores_manifest_sha256=scores_manifest_sha256,
)
audit = audit_scored_evaluation_readiness((evidence,))
print(audit.canonical_audit_json)
```

This base-host path reads retained products without loading the numerical engine,
rerunning a model or opening original outcome files. It reconciles descriptive
metrics through the existing scoring functions and preserves every requested
fold, method and target, including failed predictions and refused observations.
Vegetation and pollen have separate accounting; local pollen remains an in-sample
diagnostic. A retained source refusal without an observation body cannot be
re-executed here and is labelled accordingly.

`admit_final_evaluation_release` is the prospective engineering boundary for a
final benchmark. It requires the local-pollen-available vegetation cell and both
all-target-pollen-withheld vegetation and pollen cells under each of grouped outer
folds and predefined spatial blocks. Each protocol binds the complete canonical
split manifest, its split kind and digest. Both protocols must use the same frozen
site and alias universe, and a spatial fold cannot place one block in both training
and test. The returned receipt records that no empirical evaluation was performed
and that scientific acceptance was not evaluated.

For one fitted or training-mean all-target-withheld pollen prediction,
`freeze_authenticated_pollen_interval` attaches a governed conditional
observation interval before outcomes are available. The batch
`freeze_authenticated_pollen_rows` boundary instead requires the complete
grouped method/fold ledger. Both reopen caller-pinned prediction and uncertainty
products, check planned uncertainty units and effort declarations, and require
observation-process-only propagation with exact taxa, model and training-input
identities. The frozen prediction binds the uncertainty-product manifest and
governed draw. This verifies lineage and conditional interval semantics; it does
not authenticate historical preregistration timing, establish empirical coverage
or grant scientific acceptance.

The immutable evidence binds its projections to retained product identities.
Caller-pinned product bytes establish retained consistency; they do not
independently authenticate external raw observations. The readiness result always
states `final_evaluation_performed=false` and
`scientific_acceptance=not_evaluated`. Missing historical access timestamps,
the remaining prospective product/release joins, reviewed reference support,
thresholds and complete interval-bearing benchmark products remain explicit gaps.
A release-matrix receipt alone cannot retroactively freeze an experiment or
authenticate its source observations. Record-specific local-pollen sources and
overlapping cross-validation fits do not become an independent fixed-model
bootstrap cohort.

## Saved-product reporting

`bijux_pollenomics.reporting.lra_products.api` owns the bridge from verified saved
products to exploratory reports. It uses the host's existing static atlas writer,
map renderer and shared exclusive-output publisher. Reporting never invokes the
numerical engine. Display geometry is a separate, hash-pinned input bound to the
product and site identities; reconstruction ring coordinates do not become map
locations or geographic footprints.

The default mapped profile admits synthetic paired reconstructions with one
nonnegative, typed BP bin and explicit point anchors. Unsupported geography,
profiles or temporal support remain in the tables and refusal accounting.
Regional and local model anchors carry textual R/L cues. These are model context,
not measured vegetation, propagation edges or accepted scientific reconstructions.

Standalone REVEALS `lra-request.v1` reports project each validated regional
reconstruction row
into typed estimates using the request's sample order and coordinate identity.
The JSON and CSV retain the operation, model, taxon, native percentage text,
missing values and source locators; the saved numerical product is unchanged.
The `lra-point-reveals-request.v1` profile retains native point ages, any
reported age bounds and their status separately; points do not become age
intervals and reported bounds are not presented as propagated uncertainty.
For the admitted native Neotoma point profile, each reported younger and older
bound must enclose its paired point inclusively, with no numerical tolerance;
the analysis bin remains half-open. Synthetic requests cannot claim reported
source bounds. A different uncertainty summary requires its own declared
profile and is not inferred from these fields. This consistency check does not
authenticate a chronology or assign probability to a window.
Standalone geography remains refused by the map profile, and rendering neither
runs the estimator nor establishes scientific acceptance.

Saved regional-draw LOVE products have a table/download-only route through the
same `render_lra_report` facade and `render-lra-report` command. Retain the
required product and display-geometry bindings even though no map is produced.
The report exposes the original local fraction CSV content, source inputs,
configuration, missing values and uncertainty omissions, plus the complete
original product archive. It does not invent typed estimate rows or a regional
pollen input. Rendering performs no reconstruction or optional-engine load.
The paired signed-calendar opt-in remains unsupported for this local-only
profile and refuses before output staging; report success remains exploratory.

For a synthetic paired request whose samples explicitly declare `calendar_bp`,
set `temporal_profile="calendar-bp1950-signed.v1"` in `render_lra_report`, or use
the corresponding report command option:

```bash
bijux-pollenomics render-lra-report product \
  --expected-manifest-sha256 "$product_manifest_sha256" \
  --geometry display-geometry.json \
  --expected-geometry-sha256 "$geometry_sha256" \
  --temporal-profile calendar-bp1950-signed.v1 \
  --output signed-report
```

This opt-in preserves negative and fractional calendar BP values, with 1950 as
zero. It requires one sample per role, one shared bin and one contained source
support component per sample. The closed source-age support and closed declared
stationarity envelope remain separate in the map and downloads. Their endpoints
are finite numbers within `[-(2**53-1), 2**53-1]`; Boolean values, numeric strings,
partial missing intervals and unsupported chronology refuse. The total display
span must also fit within `2**53-1` years. BP 0 is an instant,
not a substitute for a missing age. The underlying numerical product is retained
unchanged. If both sites lack admissible display geometry, the report retains
their rows and refusal accounting and produces no map.

Retained joint-realization products use a separate lossless presentation facade,
`render_joint_lra_report`, and installed command:

```bash
bijux-pollenomics render-joint-lra-report joint-product \
  --expected-manifest-sha256 "$joint_manifest_sha256" \
  --output joint-report
```

This path performs no numerical recomputation and accepts no display geometry. It
copies the externally pinned product, preserves exact rational law mass and all
draw/bin outcomes, and emits complete-bin means plus the full ordered covariance.
Incomplete and interrupted bins retain null moments and refused/not-run mass. The
result is exploratory, has no calibrated-interval or empirical-coverage claim, and
is not publication authorization or scientific acceptance.

Signed reports use explicit younger/older endpoint controls. Fractional and point
selections retain the same endpoints through filtering, URL restoration, download
and native browser capture. This profile does not interpret HYDE calendar labels,
convert native CE/BCE or radiocarbon ages, or admit calibrated chronology. Legacy
source propagation and chronology-media profiles retain their existing scope;
signed native captures cannot be used as legacy media evidence.

One native selection controls roles, sites, taxa and bins across the table,
anchors, URL and selected download. Shared time and layer controls also constrain
mapped rows. Rows refused geographic display remain inspectable under the native
selection, with that temporal-refusal policy declared in the export. Original CSV
decimal text and missing values retain their source locators and units.

The native view has an independent digest, avoiding a cycle with the enclosing
report manifest. URLs bind that digest and a validated selection; stale or
malformed selections visibly refuse export until corrected. Selected downloads
declare their JSON serialization and hash the exact emitted UTF-8 bytes. Neither
a matching digest nor an interactive report establishes ecological accuracy.

## Supplied joint realizations

`analysis.lra.api` exports `JointLRAPlan`, `run_joint_lra_ensemble` and
`read_joint_lra_ensemble`. The `synthetic-explicit-joint-analytical-v1` profile
computes a finite law supplied by the caller. It does not estimate a prior,
posterior or chronology distribution from source intervals.

```bash
bijux-pollenomics run-joint-lra joint-plan.json \
  --input-root inputs --output joint-ensemble --cache-root child-cache
```

The `lra-joint-realizations.v1` plan pins an admitted synthetic LRA/series request
and a declaration of the joint law. Every atom supplies a positive rational mass,
one shared PPE vector, integer counts for every original sample with its original
total, and a complete calendar BP age realization. Atom masses must sum exactly
to one. Component identities bind their values; the workflow never independently
redraws components or creates their Cartesian product.
Base requests for this joint profile must not supply independent joint PPE or
regional/local pollen draw declarations or their contracts. Inherited draws can
override the modeled realization, so these declarations are refused before execution.
Reopening a retained joint product also refuses a conflicting base request.
A parent series seed profile remains in the retained parent request but is not
passed to the deterministic paired children. Each ready child is validated with
its generated evidence and effective engine configuration before numerical
execution. Engine enum labels are interpreted using their normalized spelling;
the retained request bytes are not rewritten. The taxon identity `coordinate`
is reserved for the host's generated coordinate column and is refused at
admission, including for draw-fed LOVE requests.

Explicit nonoverlapping bins allocate modeled points using
`younger_bp <= age_bp < older_bp`. Each point must also lie in its original closed
source support, including any disjoint components. Original evidence, counts and
age supports remain separate from the modeled transformations. Every draw/bin
requires exactly one regional and one local sample; missing or ambiguous pairs
remain refused. The first profile admits synthetic `calendar_bp` only.

Each eligible pair uses the existing deterministic analytical workflow with the
same realized PPE in both stages and a coupled regional result. Source rounding
and signed analytical LOVE estimates remain visible. Complete bins expose finite
mass-weighted population summaries and regional/local covariance. These are not
Monte Carlo standard errors, posterior intervals or measured ecological accuracy.
Any failed mass prevents a complete summary; failed atoms are never removed and
renormalized. Predictive pollen observations require their own forward/count layer.

New joint products using legacy radius identities and conditional source-case
products use `lra-joint-product.v2` and `lra-source-case-product.v2`.
Joint products declaring `ordered-ring-id-v1` use `lra-joint-product.v3`,
whose local coordinates include the ring ID and its retained inner, outer and
mean radii. Its reader checks the child's ordered IDs and geometry against the
request; malformed structure is not classified as nonfinite cover. V3 retains
empty child cover cells as `missing_child_cover` refusals without inferring
whether the missing value was NaN or another absence. Explicit nonfinite
values and unrepresentable finite support retain their separate reasons. V3
retains the v2 finite-law moment arithmetic and support-loss handling. Its report uses
`lra-joint-summary-download.v3` and includes ring identity and bounds in the
ordered means and covariance downloads. The host request contract still requires
strictly interior means in ordered, nonoverlapping rings.

The fixed-support source-case profile refuses inherited joint PPE draws and
regional or local pollen draws and their contracts in both the base snapshot and
individual cases. This preserves each declared parameter comparison and the
retained pooled counts; it does not qualify their scientific provenance.

The source-case reader requires distinct regional and local pooled record
identities and regional fractions within [0, 1] in both views. Local raw
cover may remain signed; the reader does not treat source rounding as an exact
regional sum. This validation applies to both retained product schemas.

Readers retain support for v1 products using
the original v1 arithmetic. V2 refuses child values whose nonzero source support
would disappear during decimal or percent-to-fraction conversion. If a nonzero
mean or covariance cannot be represented, its entry is `null` and the associated
precision field marks it unresolved. Exact checks for computed-zero covariances
are bounded; entries not checked within the budget are also unresolved. These
checks do not make the remaining floating-point moments exact.
Historical v2 ordered-ring refusals are replayed under the original v2 reader;
they are not relabeled as successful v3 results. A new ordered product requires
a new execution and retains its own identity.

The bundle retains every requested draw/bin and all child products. Reopening
requires the retained manifest digest and checks the parent-to-child request and
byte inventories without running the engine. CLI exit codes are zero for complete
computation, two for incomplete/refused work and 130 for interruption. None grants
scientific acceptance. Geometry, fall speed, taxonomy, parameter-domain selection,
spatial fitting and source/calibration authenticity remain outside this profile.

The joint report identifies local LOVE cover policy separately from the regional
REVEALS estimand in its means, covariance axes and downloads. Its v2 summary
projection binds each local policy to the retained child result-contract bytes;
an older contract without a policy field is refused rather than assigned a
policy. Explicitly recorded source-raw historical contracts remain distinct
from adjusted cover. A bin without
successful children has no observed local policy, and mixed successful child
policies are refused. This presentation does not change retained v1 joint products
or establish ecological accuracy.

### Caller-supplied joint PPE realizations

Paired analytical LRA can accept a labelled repeat-by-taxon PPE matrix using
`joint_ppe_draws`. Each row is supplied to both REVEALS and LOVE for the same
repeat; LOVE must select `shared-local-repeat-v1`. This mode requires one
regional sample, coupled regional draws, and equal REVEALS iteration and LOVE
repeat counts. The host `lra` request accepts the same matrix in
`configuration.joint_ppe_draws`, ordered by its declared taxa. Series,
optimized LOVE, and external draw bundles do not consume this option.
Rows are interpreted in repeat order; DataFrame index labels are not draw IDs.
The parent identity records the effective binary64 matrix, so it cannot recover
precision already lost before the input was supplied.

The caller is responsible for the calibration and joint distribution of these
values. This mode does not infer covariance from marginal errors, authenticate
input values, or establish empirical validity. Regional and local pollen count
uncertainty remains controlled by the corresponding stage configuration. The
historical paired profile remains the default when no matrix is supplied.

## Conditional single-site REVEALS uncertainty

`run_reveals_multisite` accepts the opt-in `PublicationRevealsConfig` profile
`reveals-single-site-delta-v1` for bins containing at most one available site.
Its labelled site and regional standard errors use the fixed-site first-order
covariance estimator, with fixed-total multinomial counts and the full supplied
PPE covariance. Choosing this profile declares every listed taxon measured,
including zero counts, and assumes independent count and PPE uncertainty. Basin
geometry, site selection, time support and PPE covariance are treated as fixed.
For peatland deposition, the single-site profile evaluates the survival
difference through a relative radial increment, preserving narrow represented
intervals and refusing unresolved subnormal values. The historical profile
retains its literal subtraction. This numerical change can alter scientific
single-site results; it does not establish source truth or physical accuracy.
The result manifest names the profile and assumptions; the published numerical
bundle preserves the taxon labels and the chosen standard errors. The engine
advertises `lra.reveals.single-site.delta-publication-v1` for this behavior.

The default `landclimii-2016-release-source-v1` remains the historical replay,
including its taxon-order-dependent uncertainty. The alternative changes the
uncertainty method and is not source replay, ecological validation, a site
bootstrap, or an uncertainty estimate for chronology, geometry or source data.
A synthetic example with correlated PPE uncertainty tests permutation and an
independent derivative calculation; it does not validate a particular dataset.

For a reproducible synthetic comparison, one 25 m radius peatland has taxa
A, B, C with counts `[100, 200, 300]`, PPE `[1, 2, 3]`, fall speeds
`[0.02, 0.03, 0.04]` m/s, and PPE covariance
`[[0.04, 0.015, -0.005], [0.015, 0.09, 0.01], [-0.005, 0.01, 0.0225]]`.
With the default 3 m/s wind and 100 km regional extent, both profiles give
cover approximately `[0.25450, 0.31651, 0.42898]`. Their standard errors are
respectively `[0.06471, 0.10345, 0.08614]` (source) and
`[0.04378, 0.03638, 0.04066]` (delta), in fractional cover units. This
illustrates the methods' different answers for an invented dataset; neither
is an empirical accuracy claim.

## Computation-content identity

Run manifests capture parameters, input identities and runtime metadata as
immutable snapshots. Nested values returned through a manifest mapping are
independent copies; `as_dict()` and `scientific_identity()` also return fresh
ordinary containers. Sequence seed entropy is retained as an immutable tuple
and exported in its historical JSON array form. To deliberately change a
manifest, construct a replacement; a replacement does not inherit a result's
valid computation seal.

The manifest builder's parameter domain is `finite-string-keyed-json-v1`:
recursively string-keyed mappings, lists or tuples, finite Python numbers,
Booleans, UTF-8 strings and null. Supported NumPy scalars use their Python values;
scientific arrays belong to the separately typed input inventory. Non-string
keys, nonfinite parameter numbers, cyclic containers and object-representation
fallbacks are refused before legacy conversion. Lists and tuples retain the
same declared sequence meaning. The builder captures the validated mapping
view once; hidden dataclass fields and later changes to a caller's mapping
cannot replace that declaration during serialization. It always reserves
`typed_input_identity` and `seed_contract`, including when their optional
generation inputs are absent, and requires a Boolean stochastic declaration.

These admission and snapshot rules preserve the existing encoding of supported
manifest values and the separate typed scientific-input version. Historical
saved receipts keep their recorded identities. The legacy canonical serializer
is not a general type-preserving representation or a source-authentication
mechanism; it remains available for compatibility.

When their content is supported, results from `run_reveals`, `run_love`,
`run_lra` and `run_lra_series` carry a versioned identity captured from their
computed content and scientific manifests before the result is returned.
Writers copy the result, validate the copy against that identity,
and serialize the validated copy. Paired and series identities also bind the
ordered child identities; their verified status requires the child checks to
pass. The ordinary checksums continue to identify the files actually written.

A caller who intentionally changes a result, or holds an older manually
constructed result without a producer identity, may use
`write(path, allow_unverified=True)`. Such output is labelled
`unverified`; it is not assigned a new computation identity. Other
existing handoff validations still apply. Existing
bundles remain readable. The typed content identity distinguishes values and
axes without relying on string representations. Results containing unsupported
values, including mutable Python objects in table cells or index labels, remain
unsealed and require the unverified publication option. The check protects
against ordinary changes between computation and
publication within the local process; it does not authenticate the author,
prevent deliberate in-process tampering, verify the input source, or establish
scientific accuracy. Reopening a host product verifies its recorded bytes and
identity graph; it does not independently repeat the computation.
The separate `run_reveals_multisite` result also carries a producer-captured
content identity. Its writer checks an owned snapshot and staged file bytes
against that identity and includes a checksummed `computation-content-identity.json`.
Changed, manually constructed or `dataclasses.replace` results without a valid
producer seal are refused; this writer has no unverified-publication option.
The check does not authenticate source data or prevent deliberate in-process
tampering. Copying, hashing and serialization require resources proportional
to the result size.

## Numerical bundle publication

Ordinary REVEALS, LOVE, paired LRA and series writers build a complete bundle
in a private sibling directory, verify required members and nested checksum
inventories, then publish using an operating-system no-replace rename. The
final path must be absent: an existing empty directory, file or symlink is
preserved and refused. Writers return the resolved published path, including
when the requested parent is a symlink. If the required no-replace primitive is unavailable,
publication refuses instead of falling back to a check followed by replacement.
The staging directory becomes the destination on success. A failed build does
not publish its result and preserves its staging directory for inspection; a
destination created by another writer may still exist.

The rename provides atomic visibility on the supported filesystem; it is not a
claim that files have been flushed to durable storage or protection against a
malicious actor able to replace paths at the same instant. The multisite
writer separately verifies its staged content and refuses an existing nonempty
bundle; it does not claim atomic multi-object capture or adversarial isolation.

## Optimized LOVE output precision

Optimized LOVE accepts `optimized_output_policy="unrounded-v1"` to retain the
binary64 cover and predicted-pollen values used by the numerical calculation
without decimal rounding before summaries or serialization. For each repeat and
ring, cover is the optimizer's nonnegative vector divided by its total and is
stored as a taxon fraction. Predicted pollen is the modeled local plus regional
deposition divided by its taxon total and multiplied by 100; it is stored in
percent. Summaries are calculated from these retained values. The objective uses
the predicted fraction and the observed count fraction plus 0.001 for each
taxon, without renormalizing that offset vector.

The default `source-compatible-v1` preserves historical output behavior: cover
is rounded to four decimals for candidate replay and differential evolution,
while SLSQP cover remains unrounded; predicted pollen is rounded to two decimal
places for all three. This policy does not alter optimization, random streams,
regional REVEALS precision or the nominal PPE assumptions of optimized LOVE.
Unrounded binary64 output does not establish empirical accuracy or source-data
quality. The host requires an engine advertising the new capability when the
unrounded policy is selected, and the saved result contract records the policy.

## Signed LOVE summary means

For each eligible binary64 LOVE summary population containing both positive
and negative finite draws and no infinities, the mean is rounded from their
exact represented sum divided by the retained count. The existing policy still
decides whether missing draws may be omitted. This avoids repeat-order
cancellation in signed analytical cover, but can change the last bits of
historical NumPy means.
Other summary populations retain their existing calculation and missing-value
policy. A per-cell integer accumulator uses work linear in the number of
draws; it has no shared cross-cell refusal budget. A nonzero exact mean too
small for binary64 rounds to signed zero. These guarantees concern represented
draws, not source truth, uncertainty calibration or empirical accuracy.
One macOS arm64 run with Python 3.11.18 and NumPy 2.4.6 summarized a
synthetic 1,000-draw, ten-ring, 31-taxon mixed-sign array, including quantiles
and standard deviations, in 0.095 seconds. This is an observation for that
input and environment, not a performance guarantee.

## Conditioned LOVE draw covariance

The covariance helper accepts only recognized draw statuses and requires each
ring to be either unsupported for every draw or supported across its draw
population. Components marked valid must be finite fractions between zero and
one. The supplied taxon axis may be a subset, so this check does not establish
that component totals close to one or that the selected mass is at most one.
Both cover-closing helpers require a Boolean ring mask matching the ring axis.
These admission checks do not validate the underlying model or authenticate
its source draws.

LOVE sample standard deviations also use a scaled-difference calculation when
their preliminary binary64 variance may be subnormal. This reduces loss from
squaring tiny differences; unrepresentable nonzero results remain missing.
It does not certify the source draws or establish a confidence interval.

For retained analytical LOVE draws, the covariance table describes complete,
valid, clipped-and-closed draws per ring in squared fraction units. When the
ordinary rational work budget cannot cover a ring with at least 100 draws, an
additional bounded exact path represents each binary64 column with an integer
numerator and a shared power-of-two denominator. It accumulates integer sums
and products before rounding each sample covariance to binary64. Its work
budget is 6,000,000 scalar operations per result, in ring order, with at most
100,000 input cells per ring and 256 bits per aligned operand. The result
contract records these limits. If a limit is exceeded, the existing conservative
fallback reports uncertified entries as `numerically_unresolved`; an exact
nonzero covariance that underflows binary64 is also unresolved. A constant
column or an independently certified exact zero remains zero. These limits
bound this calculation, not the statistical uncertainty in the underlying model.

These work limits are shared across a result, not reserved independently for
each ring or taxon. Rings consume the rational and integer budgets in their
supplied order. If fallback is needed, the exact-zero budget is spent while
traversing taxon pairs in supplied order. A permutation can therefore change
which entries are certified before a budget is exhausted, even when the
represented draws and identities are unchanged. The table labels rings by
their supplied positions; comparisons across permutations must first map those
positions back to the same ring identities. An unresolved entry is not a
numerical zero. With at least two valid draws, constant columns have exactly
zero covariance with every column; fewer draws cannot establish a sample covariance.
This is a deterministic, resource-bounded certification policy; it does not
imply that the uncertified covariance is nonzero or that reordered ecological
observations have changed.

For exact common-scale integer draws, the finite-covariance proof also relates
each numerator row sum to the centered totals of the represented draw rows.
It does not require those totals to be equal: equal totals make the row sum
zero, while differing totals can produce a nonzero row sum. A synthetic test
conditions raw draws using the LOVE implementation, encodes the resulting
binary64 values exactly, and checks their matrix and denominator with the
existing Lean checker. Python separately checks the row-residual identity for
those values and an exactly closed control. This does not certify a retained
scientific cohort, floating-point matrix row sums, or source correctness.

A separate synthetic 31-taxon run exercises the public analytical LOVE
workflow and encodes its six valid conditioned draws for one ring. The finite
checker validates the complete exact integer covariance numerator and sample
denominator; the test compares all 961 rounded entries with both the workflow
table and its saved CSV. It refuses altered matrix and denominator witnesses.
The checker does not verify Python's input encoding, the source model, or
exact positive semidefiniteness after binary64 rounding.

The finite proof also accepts an ordered vector of integer numerator and
positive denominator pairs. It constructs a common denominator and proves
that every aligned numerator preserves its original fraction by cross
multiplication. For a checker-accepted covariance matrix, the resulting
quadratic numerator is nonnegative and its combined denominator is positive.
The optional weighted checker request validates the ordered fraction pairs,
the represented matrix, and the supplied quadratic numerator and denominator;
it returns a distinct acknowledgment when all agree. A synthetic consumer
test compares that checked quadratic with Python exact fractions on the LOVE
matrix. The formal alignment is a
product-of-denominators witness, not an efficient production encoder. Its
claim is stated using integer pairs; it does not establish a theorem over
Lean `Rat`, real weights, or floating-point positive semidefiniteness.

For integer draw representations, Lean also proves that the centered Gram
numerator is the cross-product numerator multiplied by the draw count, and
that independent integer rescaling of two columns rescales that cross
numerator by the product of their factors. A synthetic real-conditioner test
compares the two production covariance algorithms with exact fractions and an
existing matrix checker, including unequal column denominators and numerical
underflow. The proof does not verify the Python representation or establish a
general binary64 rounding bound; the source population and numerical backend
remain separate premises.

On the synthetic test `test_actual_love_reports_large_conditioned_covariance`
with seed 42, 31 taxa, 1,000 draws and ten supported rings, the
actual analytical LOVE workflow and its saved covariance table produced 9,610
estimated cells. The focused test, including Python and pytest startup, LOVE
calculation, exact rational reference checks and bundle serialization, took
4.97 seconds wall time and 210,649,088 bytes peak resident memory on macOS
27.2.1 arm64, Python 3.11.18 and NumPy 2.4.6. This single measurement is a
reproducibility reference, not a performance guarantee or ecological validation.

## Supplied fixed-total pollen counts

The direct Python `run_reveals` and `run_love` APIs accept the optional
`supplied_pollen_contract="fixed-total-counts-v1"` for explicitly supplied
positional count draws. This opt-in requires `input_ownership="snapshot"` and
explicit draws in ordinary numeric arrays or supported immutable nested lists;
labelled draw tables and object-dtype arrays are outside this snapshot profile.
Every observed count and draw count must be a nonnegative
integer exactly supported in binary64, the observed total must be positive
and no larger than 2^53−1, and each draw must preserve that sample's exact
total. A draw also cannot create a count for a taxon whose observed count is
zero. REVEALS checks each sample and repeat; LOVE checks every supplied repeat
and ring, including its shared-local and optimized positional draw forms. The
scientific manifest records the selected contract. Capturing inputs is sequential,
not an atomic snapshot against concurrent mutation.

These checks establish that the supplied vectors satisfy count support for the
declared fixed-total model; they do not establish that the draws actually follow
a multinomial distribution, are independent, or are scientifically appropriate.
The fixed-total opt-in covers explicit arrays, not callback samplers or
percentage-valued draws. Omitted contracts preserve
the existing supplied-draw behavior for source replay and counterfactuals.

For explicit counterfactual pollen compositions, direct `run_reveals` and
`run_love` also accept `supplied_pollen_contract="percentage-composition-v1"`
with snapshot ownership. Each supplied vector uses **percentage points**, has
finite components in 0–100, and must sum to 100 within an absolute 1e-10
percentage-point tolerance computed on the represented numeric values. The
same sample/repeat/ring axis shapes apply as for fixed-total draws. The
declaration permits a positive value for a taxon absent from the observed
sample; it asserts a representation, not a multinomial or empirical sampling
law. Admission does not rescale the supplied values; the existing REVEALS and
LOVE equations subsequently use relative weights as usual. The manifest records
the declaration. Snapshot capture is sequential, not atomic against concurrent
mutation. Callback samplers and an explicit historical replay declaration
remain outside this profile.

Coupled `run_lra` can additionally take `regional_pollen_draws` and
`local_pollen_draws`, each with its own `regional_pollen_contract` or
`local_pollen_contract` set to one of the fixed-count or percentage profiles.
Each supplied stage requires a declaration and snapshot ownership. The parent
captures both arrays before either stage and records their identities; the
regional stage still passes its own REVEALS cover realizations into LOVE.
The exploratory host's `lra` request accepts the same four configuration
fields, requires an engine advertising the paired capability, and records the
declared draw units. Product publication and reopening compare the request's
draw identity with parent and child manifests. This correspondence check does
not prove that a deliberately falsifying engine used those values internally.
Direct Python `run_lra_series` also accepts `regional_pollen_draws_by_coordinate`
and `local_pollen_draws_by_coordinate`, each a sequence of `(coordinate, draws)`
pairs with a stage-specific contract. Each supplied stage must cover every
exact series coordinate once; values are captured before any child runs, and
child manifests bind each coordinate to its stage draw hashes and declarations.
Arrays use the pollen-table taxon order and carry no independent taxon labels.
Snapshot capture is sequential, not atomic; the count and percentage admissions
retain the same limits and do not establish a sampling law.

The host does not expose these fields for series, standalone REVEALS or LOVE;
callback samplers and an explicit historical-replay declaration remain outside
this paired profile. These contracts assert admissible representations, not
the sampling law, ecological validity or scientific acceptance of a run.

The finite conditioned-variance witness checks a supplied complete-case draw
axis through its exact centered sum of squares and sample denominator. A
synthetic 31-taxon, 1,000-draw LOVE consumer test also checks selected emitted
and serialized diagonal values against the correctly rounded represented-input
rationals. This is a diagonal arithmetic check, not a proof of whole-matrix
positive semidefiniteness, closure, physical validity or ecological accuracy.
