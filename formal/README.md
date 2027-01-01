# Formal proof workspace

## Common Swedish pollen denominators

`swedish_denominator_support.source.inspect_source` reconstructs the pinned
native sample and age rosters for the two represented lakes, reconciles each
window with the prepared counts and trajectory report, and checks every
originally qualifying row with the denominator-envelope checker. The optional
`selected_labels` argument supplies one shared panel for both lakes and both
windows; a zero denominator is reported as unavailable. The existing published
report is not changed. Call the function with a repository `Path` and the path
to the compiled `denominator-envelope-checker`.

For the pinned report and its 164 represented extra labels, four of ten
originally qualifying transition/threshold rows retain both site directions
and thresholds for every common panel; the other six have checked attainable
counterexamples. The other 38 rows were already unqualified and are retained
as such. For the Alnus transition from bin 2 to bin 1, adding only the reported
Corylus label to the shared base panel reverses the represented BOKE direction
while the BUS direction remains negative. This is a conditional denominator
sensitivity of these source windows, not a reconstructed ecological reversal.

For an oriented increase, the checker uses positive starting denominators A, B,
fixed taxon counts p, q and a positive rational threshold n/d. It checks the
integer inequality `d*q*A - d*p*B >= n*A*B`. For each possible first
denominator A, an envelope bounds the second denominator B from above. The
checker validates the initial state, both include/exclude transitions for
all represented labels, and the final inequality at every envelope state.
Increasing B can only decrease the cleared margin at fixed positive A, so the
inductively checked envelope proves the inequality for every represented
common subset, including when its entries overapproximate attainable states.
A failed decision instead supplies one exact Boolean mask, whose endpoint and
failure are independently checked. Decreases are oriented by swapping the two
windows. The source host reports each such same-mask difference at both lakes;
different site counterexamples need not be a single joint counterexample.

The observed native-label convention assigns no reported count where a label
is absent from a sample; this is not biological absence. The conclusion is
conditional on represented samples, point ages, taxon labels and a fixed common
panel. An additional-label key is the exact reported `variablename` spelling;
the host does not reconcile taxon identifiers, synonyms or sample context
across occurrences. It does not independently verify sources, ages or taxonomic
identity.
Lean verifies the represented integer certificate and mask, not Python source
parsing, report reconciliation, rational encoding or executable custody.
The host checks byte identities and rereads source and owner files after the
analysis, which is not an atomic snapshot or a change-and-restore guarantee.
An unchanged report is not evidence that a different source cohort is covered.


## Conditional oldest modeled cereal windows

`source_completion.landclim_cereal_screen.source` reads the retained Nordic
modeled grid, the source mean and standard-error archive, the quality workbook
and the PFT mapping. It checks the 75 source-grid owners over 25 windows,
reconciles each component and AL value to its source row, and exercises the
maintained modeled-panel and per-feature publication projection. It preserves
307 no-pollen windows and five zero-mass windows as unavailable. Both high-
and low-quality source windows remain represented. The account is available
on demand with `python -m bijux_pollenomics_dev.source_completion.landclim_cereal_screen.source REPOSITORY --checker CHECKER`.

The represented mean for the hypothetical grouped-variance calculation is the
exact sum of the two separately printed component means. The separately printed
AL mean is a different represented value; it is checked to agree within
1e-10 percentage points, not asserted exactly equal. The printed AL decision
uses the AL mean and AL standard error; each component decision uses its own
mean and standard error. Strict `mean > standard error` treats equality as a
failure. Twelve admitted windows change decision when grouping is changed,
but the oldest available passing window agrees for every represented grid:
50 hits and 25 no-hit outcomes. A no-hit result is conditional on available
windows and is not a taxon-absence or cultivation-onset claim.

For each row, interpret the component standard errors as the nonnegative
marginal scales of two hypothetical estimation errors and choose any covariance
between minus and plus their product. The group variance is then bounded by
`(seA-seB)^2` and `(seA+seB)^2`; endpoint correlation choices attain these
bounds. The Lean checker verifies exact represented integer comparisons,
descending window identities, both printed first-hit calculations, the complete
variance/grouping/hit census, and a stable first hit for every passing/failing
pattern compatible with those bounds. It also composes bounded integer covariance
choices with the checked first-hit result.
That Boolean theorem also applies to real-valued bounded variances by their
comparison outcomes; it does not formalize the real-number construction, infer
a covariance model, or cover a different group mean. Component errors and
between-window correlations are not assumed independent. Missing windows are
not filled, and an entirely unsupported grid is refused.

Inputs are modeled results from Fyfe et al. (2021), PANGAEA 937075,
[doi:10.1594/PANGAEA.937075](https://doi.org/10.1594/PANGAEA.937075),
CC BY 4.0, in the context of Githumbi et al. (2022),
[doi:10.5194/essd-14-1581-2022](https://doi.org/10.5194/essd-14-1581-2022).
Underlying pollen-input rights, source correctness and ecological validity
remain separate. Lean checks decoded integers, not source parsing, JSON
transport or binary64 computation. The host resolves and hashes the checker,
checks pinned source bytes and requires the loaded host and selected consumer
modules to match their owner paths in the requested checkout before and after
execution, and checks the resulting keyed projection. These endpoint checks
are not atomic and cannot detect a change followed by restoration or prove
in-memory code equivalence. No retained
published figure is rewritten.

## Finite cereal-category owner overlap

`bokesjon_pilot.owner_union_incidence.inspect_krag` calls the retained KRAG
reader and binds the sample roster and two category IDs to a caller-declared
finite universe and maximum number of owners per element. `construct_witness`
also accepts an explicit represented roster. It keeps a missing count distinct
from zero, constructs one incidence and category witness and sends it to the
`conditional-owner-incidence-checker`. The checker path is resolved and its
bytes are hashed before and after launch. Source and the two reader-file
identities are also rechecked after the call; these are not atomic snapshots
and cannot detect a change followed by restoration. Both functions accept
the compiled checker path. The host admits at most 64 owner rows, 256 universe
elements and a maximum-owner parameter of 256; larger inputs are refused. The
checker also limits rows and universe elements, but its JSON parser does not
limit integer-token size and is intended for trusted local inputs. No published source
account is replaced.

For owner lower counts l_i, any represented universe of n distinct elements,
with no element in more than k owners, satisfies n >= max_i(l_i) and
k*n >= sum_i(l_i). Lean proves these general bounds by double-counting the
finite owner incidences. The checker verifies unique owners, nonempty incidence
columns, the declared cap, exact known category counts, and each owner's category
union against its incidence columns. It also checks a complete partition of
fully reported owners into caller-selected groups. For each group Lean proves
that the sum of owner lower bounds equals the pooled-category lower bound plus
the smaller total of positive and negative owner imbalances. Equality holds
exactly when one imbalance total is zero. Missing-category owners are excluded
from this pooled-count comparison rather than silently assigned zero.

The following mathematical construction gives sharp attainable sizes under
this finite model. For a proposed n > 0, each owner has lower l_i and upper
u_i = min(n, a_i+b_i) when both counts are known, or n if either is missing.
Feasibility requires every l_i <= u_i, sum(l_i) <= k*n, and n <= sum(u_i).
These conditions are sufficient: choose integer owner union sizes in [l_i,u_i]
with total q = max(n, sum(l_i)); concatenate their segments on a circle of n
positions. Each segment visits distinct positions, every position is visited,
and each is visited at most ceil(q/n) <= k times. Within each owner, choose
category sets with the known counts and the selected union size; an omitted
category is free in this hypothetical completion. For n = 0, all represented
category counts and owner unions must be zero. Thus the minimum is
max(max_i(l_i), ceil(sum_i(l_i)/k)), with zero for an empty roster. The host
constructs an explicit witness and the executable checks that witness; the
cyclic existence argument itself is not a Lean theorem.

For the retained four KRAG owners, the reported-cell lower bounds are
6, 6, 4 and 11. Their sum is 27 under disjoint ownership; hypothetical
multiplicity limits of two and four instead have attainable conditional minima
14 and 11. These witness completions choose values for omitted categories;
they do not establish those values in the source.

These are conditional represented-count models. The source does not establish
that owners share grain identities, that a chosen k is empirically correct, or
that any witness is a historical arrangement. Source-file and owner mapping,
Python's witness construction and JSON transport are outside the Lean proof.
No distinct-grain, biological, pollen-sum or chronology claim follows from a
reported observation or sample total.

## Common Swedish pollen bin-origin shifts

The source-bound account `pollen_reconstruction.swedish_pollen_phase` reads
both pinned native pollen datasets and their retained trajectory report. It
retains 69 BUS and 52 BOKE sample owners, selected point ages, native and
16-taxon counts, and the 48 ordered taxon/threshold comparisons. At zero shift
it reconciles every site/window count and calls the maintained
`swedish_lake_trajectory._pollen_status` for every retained decision. Shifted
cells use separately implemented exact-integer host and Lean classifiers; the
maintained consumer is not rerun on shifted inputs. The account is available
on demand with `python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_pollen_phase REPOSITORY --checker CHECKER`.

A single common shift p ranges over (−250,250] years. Native printed ages
are encoded exactly in tenths of a year; every shifted window retains the
original 500-year width and half-open sample-bin convention. The host supplies
121 contiguous cells (lo, hi] and one bin per source sample in each cell. The
checker validates the whole partition, each sample assignment and all 48
status codes using exact count cross-products for both denominators and both
thresholds. The checked theorem covers every monotone comparison cut against
the integer boundaries, including the cut induced by any real shift in the
domain: exactly one cell contains it, every represented sample has exactly the
certified bin, and the cell's codes equal the checker classifier. Lean does
not construct the real numbers or verify the host encoding. Equal threshold
changes are included. Missing sample support, zero denominator support and weak effects are
separate dispositions. A sample at a cut remains in the cell ending at that
cut; no independent lake-specific shifts are admitted.

In the represented source and this declared domain, the Alnus opposition for
the 5000–5500 to 4500–5000 BP comparison holds on (−92.2,12.4] at the
0.5-point threshold and (−92.2,8.8] at the 1-point threshold. At +9 years
the stronger result is unavailable as an opposition. These are moving-window
sensitivity statements, not probabilities or estimates of a real vegetation
transition. Ages, chronology selection, taxonomic identity and source
correctness are premises; no age uncertainty is propagated. Exact decimal
phase arithmetic is not a proof of all binary64 shifted computations.

The checker proves propositions about decoded integers, not source parsing,
raw JSON duplicate-key handling, Python transport, executable custody or
physical truth. Its parser is intended for trusted local input. The host
resolves and hashes the checker, hashes its source and runtime owners and
rereads source bytes and those identities after execution. Such endpoint checks
are not atomic and cannot detect change followed by restoration. No retained
published report is rewritten.

## Conditional bounded population moments

A finite nonnegative weighted law with positive total weight and represented
values between zero and a shared upper limit satisfies the population-variance
mean bound. A separate integer checker compares one represented mean and
uncertainty against the 0–100 bound. The source adapter reads the same
digest-checked LandClim archive byte snapshot for both native tokens. The source
labels its uncertainty as standard error; interpreting it as population SD
and assuming 0–100 units are explicit hypothetical premises. Sample SD has a
different denominator and is not screened by this profile. A passing marginal
bound does not establish joint realizability. The finite-law theorem excludes a
law encoded at its specified common weight/value scale when the integer screen
fails. General rational rescaling, exact host encoding and the connection to
any source population remain premises. Source identity is a byte pin, not source
authentication or a claim of scientific error.

## Selected inverse calibration branches

The inverse-calibration checker binds one interior point and nonflat mean
segment to its exact represented age-width / mean-difference ratio. The host
first checks source-adjacent knot selection and forward interpolation; the
returned ratio has units of calendar BP years per radiocarbon-mean year. Knot
endpoints and flat mean segments are refused. A separate selected segment can
have the same interpolated mean and uncertainty with a different inverse
slope, so this is not a globally unique inverse. The Lean theorem establishes
exact cross-products and the represented branch relation, not an analytic
derivative theorem, source authentication, an error-law inversion or a
posterior. Source curve bytes, rational encoding and checker identity remain
caller premises. The source-enabled test requires `BIJUX_INTCAL20_CURVE`;
without it, the hosted test exercises synthetic branches only.

## Shared SEAD support allocations

The coverage-credit checker can validate one supplied allocation of each
represented supported year across its source claims. Every year has unit
credit, off-support claims receive zero, and all reported claim totals come
from the same allocation. This is a witness check: refusal does not establish
that no other allocation exists. A separate conservation screen proves that
complete claim totals whose sum differs from the number of supported years
cannot arise from a shared allocation. Matching the sum is inconclusive: it
does not establish feasibility or individual support. Credits describe represented source support,
not probability, dating precision or continuous occupation. Source identity,
Python rational encoding, checker executable custody and the scientific
meaning of the input claims remain premises. Common-denominator construction
has no resource bound and is intended for trusted local inputs; the checker
timeout does not limit work performed by Python before process launch.

## Represented spatial baseline mixtures

The represented-mixture checker bounds the exact difference between a captured
baseline output and the weighted mixture of its supplied binary64 inputs,
using a caller-declared rational tolerance. It also checks that the recorded
weights divided by the recorded denominator sum to one within that tolerance.
The denominator is the represented value actually recorded; it is not assumed
to equal the exact sum of the represented weights. Ridge is not a mixture.

`bijux_pollenomics_dev.source_completion.nordic.represented_mixture_account`
compares a caller-pinned result manifest, candidate roster, prediction table,
country prediction records and explicit refusals before invoking the checker.
It checks the selected country scope and records the number of rational checks;
missing or duplicated target/method rows and changed table values are refused.
The account also compares each captured mean, nearest-site and inverse-distance
triple against the mean row's donor roster, distances and compositions. It checks
recorded ties, zero-distance selection and represented weights; this is a
host-side cross-method consistency check, not independent donor or geometry
verification.
A manifest pin identifies bytes, not the original source or producer. Python
float decoding, rational encoding, executable identity, input acquisition,
method-specific donor selection, physical correspondence and scientific
interpretation remain outside the Lean theorem. The bound applies to the supplied
represented values; it is not a universal floating-point error bound or an
ecological relevance claim.

The optional `--include-removal` account reconstructs each baseline after one
captured donor is removed and summarizes changed, unchanged and refused
scenarios. It first requires the captured original to match its reconstruction;
fewer than two remaining groups is refused. These are conditional hypothetical
changes to represented inputs, not native producer replays or causal effects.

The opt-in `runtime-python-sum-v1` roundoff profile replays Python's `sum`
using the executing interpreter and records its version and implementation.
It measures one aggregate reduction error against the exact represented
products, not the internal summation steps. The error bound divides by the
recorded represented denominator and does not bound rounding in its creation.
Neither interpreter metadata nor a matching result authenticates the original
capture's runtime. The default left-fold profile remains available for its
specified historical arithmetic; callers must select the supported profile.

The optional `--include-roundoff` account replays the represented arithmetic
and sums exact rational errors measured at each product, addition and division.
It reports a data-specific absolute bound and whether that bound fits the
declared tolerance. The bound is host-computed for a replay matching the saved
output. With `--roundoff-checker`, Lean also checks the submitted common-scale
signed error decomposition and tolerance inequality. The host still supplies
and encodes the terms; this is not an a priori floating-point or source proof.

To trace a declared target, pass `--target-country`, `--target-site` and
`--target-bin` together. The output retains the three baseline predictions,
recorded donor inputs and, when requested, individual removal scenarios. A
captured refusal remains a refusal; a target outside the roster is rejected.
Ridge is not included in this mixture trace. The caller remains responsible for
the source, checker identity and rights to use the returned records.

For a retained capture and an independently selected checker, run:

```sh
python -m bijux_pollenomics_dev.source_completion.nordic.represented_mixture_account \
  --source "$capture" --manifest-sha256 "$digest" \
  --country DK --country FI --country NO --checker "$checker" \
  --tolerance 1/1000000000000
```

The cross-core order checker accepts a common strict ordering and a set of
vertex-disjoint reversals between two supplied point-age orderings. Its theorem
shows that each reversal forces a distinct omission and that a common ordering
attaining this bound is largest among represented samples. The retained Neotoma
consumer binds the supplied sample IDs, core labels and ages to the pinned
[ABBO and DALMUT join](../docs/report/source-relations/neotoma/legacyage-chronology/sample-depth-join.csv),
then checks its 140-sample ordering and 38 disjoint reversals. Tied point ages
are refused. The join has 56 strict reversals among 7,597 cross-core pairs;
the disjoint 38 provide the exclusion bound. The common ordering checks pairs
within each core as well as pairs across cores. The theorem does not authenticate
the source, the Python encoding or the caller-supplied checker. It neither proves a
posterior chronology nor recommends excluding observations. The checker reads
JSON before enforcing its 200-row and 100-pair limits and is intended for
trusted local inputs.

With the developer package installed and a trusted checker built from this
workspace, print the retained sample IDs and signed reversal gaps with:

```sh
python -m bijux_pollenomics_dev.lra_validation.chronology.cross_core_order "$REPOSITORY_ROOT" "$CHECKER_PATH"
```

A checker hash or successful return does not authenticate the executable's
origin.

The depth-necessity checker compares a largest strictly separated chain with a
largest chain after one represented age band is removed. If the maximum becomes
smaller, that band is in every maximum chain; if it stays equal, a maximum chain
exists without it. The checker refuses duplicate bands so the source consumer
can map a represented band to one sample. It does not distinguish samples that
are sometimes selected from those never selected, count all maxima, authenticate
the source or checker, or establish a posterior chronology. The executable
reads JSON before enforcing its 200-band limit and is intended for trusted
local inputs.

For the pinned alternative-chronology report, the source consumer checks all
131 comparable bands at Neotoma site 12 and all 28 at site 3009. Six and two
bands respectively are required in every maximum chain; four additional site
12 samples remain refused. These are conditional statements about the supplied
closed marginal bands. The consumer reports the collection-unit and chronology
identities and the comparable claims' source age metadata. The retained report
does not specify a depth unit; depths are used only for their ordering.

The separate `retained_membership` consumer constructs a proposed maximum chain
through each represented band and submits each full-length proposal with the
global hitting bound to the existing depth-order checker. A successful check
witnesses that the represented band occurs in some maximum chain; an unwitnessed
band remains unresolved. Together with an independently checked deletion result,
a positive witness and an equal reduced maximum identify a band appearing in
some but not all maxima. Python supplies the source-to-band and depth-order
mapping; neither source custody nor the caller-supplied checker is authenticated
by these checks. This does not count maxima or establish a posterior chronology.

The HYDE scenario-support checker proves a lower bound on cells that cannot
satisfy lower ≤ base ≤ upper from the three zero counts, and constructs nested
0/1 supports that attain the bound for arbitrary feasible counts. The bound
also holds for any represented type with decidable equality and comparison
whose nonzero lower and base values are strictly positive, including
nonnegative values in an ordered domain. A source
consumer reads the pinned ISO mask and scenario grids, converts each exact
decimal triple to nonnegative integers with a shared scale, and submits the
resulting cells and observed counts to the checker. Python performs source
identity, grid alignment and decimal encoding; Lean does not authenticate
those inputs. The caller must supply a trusted checker build; its recorded
hash alone does not authenticate its origin. The sharpness witness does not
claim that the retained values
attain the bound. A zero bound is inconclusive even if observed values reveal
violations. These results do not establish a provider error, field truth or
probability interval. The executable reads unbounded JSON before enforcing
its 12,000-cell cap and is intended for trusted local fixtures, not an
untrusted-input service.

The HYDE trajectory theorem proves that a recurrence over any finite list of
scenario identifiers and a decidable comparison returns a feasible traceback
whose strict-fall count is at least that of every feasible history with the
same final scenario and switch budget. Rows and traces in the theorem are
newest first. Its value
lookup is total, with zero as a fallback; the source checker refuses incomplete
rows before calling it. The executable accepts the retained three-scenario,
seven-year profile, and the host binds and exactly scales the source decimals
and independently enumerates all 2,187 paths per country. The theorem does not
authenticate the supplied table or checker binary, infer probability or
interpolation, or establish field truth. The executable reads JSON before
checking its shape and is for trusted local fixtures only.

The native-calendar-order checker verifies a represented, closed pair of CE,
BCE or calibrated-BP endpoints under a positive common scale. Its arithmetic
lemmas record that CE-to-BP reverses ordering and BCE-to-BP preserves it. A
CI-only consumer compares the compiled checker with the SEAD native-direction
function, including a hash-pinned retained witness. The proof assumes the
caller supplies the correct system, literal endpoints and exact scale; Python
decoding, source identity, chronology admission and open-endpoint meaning are
not established by Lean. Production does not invoke the checker.

The pairing checker also shadows the observation-source reader's native row
uniqueness check using an injective test encoding of declared sample and row
identifiers. Its finite theorem applies to the encoded keys supplied by the
test; it does not authenticate identifiers, prove the Python encoding, or
establish the scientific independence of source observations.

The two-taxon relabel library checks finite integer panel counts and net
within-panel transfers. Its soundness theorem checks a strict original
cross-product direction, feasible net counts, an exact net-distance witness,
and all cheaper feasible net displacements. A separate theorem bounds the net
distance of any sequence of single-grain edits by its length, so a shorter
sequence ending in feasible counts preserves the strict direction. Ties count
as a changed direction. This library does not establish that the witness can
be allocated to individual source owners, authenticate count or taxon inputs,
or establish an ecological interpretation. The Krageholm source-account
consumer supplies two compiled checkers: one verifies its decoded owner roster,
six window memberships and sums and the other checks each relabel minimum. The
caller checks the retained source hash and allocates transfers to selected
owners; Python decoding, checker executable custody and that allocation remain
outside the Lean proof. The full pollen sum is not a qualified terrestrial
denominator, and none of these checks admits the source as field truth.
The associated response-ratio checker compares exact count cross-products and
a positive represented rational baseline. An endpoint-margin theorem proves a
strict direction for all ratios in the represented ±10% rational box, and an
endpoint theorem witnesses both directions when the box crosses the threshold.
The host supplies the pinned working profile and binary64 kernel products;
their physical validity and floating-point error remain outside the proof.

The Lean library groups proofs by their mathematical ownership:

- `Pollenomics/Data`: decoded input pairing and count relations.
- `Pollenomics/Time`: age-window membership and interval relations.
- `Pollenomics/Propagation`: finite shared-support chronology consistency.
- `Pollenomics/Methods/REVEALS` and `Pollenomics/Methods/LOVE`: method-specific relations.
- `Pollenomics/Statistics`: resampling and variance witnesses.
- `Pollenomics/Commands`: JSON checker entry points, organized by the same domains.
- `Tests`: statement examples and axiom audits, organized by domain.

The shared-age checker verifies equal integer ages for repeated observation and
chronology-claim keys under a caller-supplied positive common scale. Its ordering
theorem excludes a strict middle point between equal endpoints. A CI-only shadow
test encodes supported Python integers and finite floats exactly and compares the
checker with the joint path consumer. The proof is conditional on the supplied
identity mapping and encoding; it does not authenticate source identity, date a
confirmation observation, prove continuous chronology coverage or validate
geodesic calculations. Multi-observation support remains conservative: an event
may list confirmation observations without identifying which one owns its age.

`Pollenomics.lean` imports the proof library. `lakefile.toml` declares the
checker executables and `lean-toolchain` pins Lean. CI builds a copy under
`artifacts/`, kernel-checks the environment, checks each named theorem's
transitive axioms, and runs Python integration tests against the built
executables. The axiom-log validator lives in the development package, outside
the Lean workspace. Each statement below describes its own trust boundary;
building the library does not extend those guarantees.


Run the existing Lean build, independent kernel check, named axiom audits and
selected consumer tests together with `make lean-check`. The command requires
the pinned Lean 4.28 toolchain on `PATH`, `uv`, and Python 3.11 for the
consumer environment. It creates an isolated build and test environment under
`artifacts/` and prints its location; the run does not remove earlier evidence.
A later run can reuse a gate-owned root by setting `LEAN_BUILD_ROOT`; it will
rebuild and independently recheck the workspace before using its artifacts.
The hosted exact-input workflow uses the same gate stages after installing its
pinned Linux toolchain. For diagnosis, `make lean-prepare`, `make lean-build`,
`make lean-lint`, `make lean-test`, `make lean-audits` and `make lean-consumers`
accept `LEAN_BUILD_ROOT` as a direct child of the
repository artifact directory. Prepare requires a new path; later stages
require that gate-owned path and matching build and audit receipts. A single stage does not stand in for the
full gate. The audit stage elaborates every authored Lean source and
audit with warnings treated as errors, checks basic source whitespace, and
verifies that an unused-variable control is rejected. `lean-test` runs the same
strict examples and named axiom audits as `lean-audits`. Four declaration-local
constructor-name exceptions preserve the existing `zero` named argument in
LOVE draw accounting; other warnings remain enabled. Lean's dependency parser
also checks the owned dependency graph from the public root and every proof
module. A path from a proof root to a command module is refused, as are missing
owned sources or objects. Command entry points may import proof modules; the
public library root remains an intentional export. The build separately checks
source-level reachability of authored `Pollenomics` modules from the current
library root and default checker roots, using Lean's dependency output. After
the build, this reachability check and the independent kernel recheck run
concurrently; both must finish successfully before the build receipt is issued.
Audits in `Tests` have their own gate. The pinned `lake shake --keep-public` cannot
assess unused imports here: it requires Lean's `module` declaration, which
these files do not use. No import is removed on that basis. These checks do
not establish source-to-object equivalence, external dependency closure,
arbitrary Lake configurations or scientific validity of the full pipeline.

Local build receipts fingerprint the gate runner and dependency-graph policy,
the resolved `lean`, `lake` and `leanchecker` executables, the selected Lean
shared runtime and the compiled proof tree. Checker consumers load the
receipt-bound runtime from the build tree with inherited loader overrides
removed. Direct Bökesjön certificate
issuance also requires that controlled loader environment. The receipt does not
authenticate other shared libraries, the complete toolchain installation or
operating-system dependencies. Local toolchains remain trusted. Hosted CI
verifies its initial Lean archive against the pinned digest before extraction.

### Hosted exact-input verification

The path-filtered exact-input workflow builds and independently rechecks the
proof tree once. A separate audit job checks the named statements and axioms;
eight consumer jobs prepare concurrently and wait for that audit to finish. The
`exact inputs` job succeeds only after the build, audit and every consumer job
succeed and their receipts, test assignments and checker observations agree.
The repository's required `verification-ready` context is a separate source
admission check; it does not itself run the exact-input workflow.

The build job publishes a full proof artifact for the consumers and a smaller
audit artifact containing the proof library, Lean runtime and pairing checker.
The audit manifest binds those files to the validated full-build receipt,
checkout and workflow run; it is a change detector, not a signature. This design trusts the
successful build job and GitHub's same-run artifact transfer. Consumers use
the full build, require the actual audit receipt, and recheck both receipts
before and after their tests. No proof build is reused across workflow runs;
artifacts are retained for seven days for diagnosis. These checks do not
authenticate the runner, artifact service or complete toolchain installation.

Consumer test placement uses nonsemantic runtime hints; every collected test and
checker owner remains required regardless of its assigned shard. Hints drawn
from [three hosted runs](https://github.com/bijux/bijux-pollenomics/actions/runs/49523390241)
were evaluated by training on two runs and replaying recorded test times from
the third. The estimated slowest shard changed from 70.0 to 60.6 seconds,
94.2 to 72.0 seconds, and 72.0 to 65.6 seconds across the three held-out
comparisons. These are scheduling estimates, not measured end-to-end speedups;
checkout, environment setup, queueing and interactions between tests remain
outside the estimate. The other observations are
[here](https://github.com/bijux/bijux-pollenomics/actions/runs/49524847982) and
[here](https://github.com/bijux/bijux-pollenomics/actions/runs/49526902111).

The advisory `consumer_cost_profile` derives timings from a full-checkout
reference plan, audited build and audit receipts, and one plan, checker
observation and JUnit report for every consumer shard. It validates the retained
inputs through the distributed aggregation owner before extracting testcase
seconds from the validated JUnit bytes. Required and undeclared skips, missing or
extra shards, wrong heads and inconsistent receipts are refused.

For comparison, supply at least two distinct workflow run IDs and artifact
directories for the same checkout, with matching collected nodes, required nodes,
checker ownership and identical successful-node sets. The output records the
checkout SHA, supplied run and attempt labels, observed-node counts, JUnit
seconds, the three-second selection threshold and decisecond hint units.
Run labels and artifact contents are not proof of their own provenance: the
caller must independently authenticate the full-checkout reference, successful
GitHub jobs, artifact origins and distinct workflow runs. A fabricated or
truncated reference and workers that agree with it can pass these checks. A
plan from different cost-hint code can be refused; use the source revision that
created the observations. These advisory weights do not establish a wall-clock
speedup, queue time, setup cost or scientific validity.

```sh
PYTHONPATH=packages/bijux-pollenomics-dev/src python -m \
  bijux_pollenomics_dev.ci.formal.consumer_cost_profile --head "$GITHUB_SHA" \
  --run "$FIRST_RUN_ID:$FIRST_ATTEMPT" artifacts/first-run \
  --run "$SECOND_RUN_ID:$SECOND_ATTEMPT" artifacts/second-run
```

For pull requests, the expected checkout SHA in the reference plan may be the
synthetic merge commit rather than the pull request head. Check it against the
actual workflow event before running the profile.

For qualification, a manual workflow run can compare the distributed test
population and skip dispositions with the serial gate, or deliberately fail a
consumer to check that the aggregate fails. To roll back the distribution,
revert the workflow change and restore the serial exact-input job with its
original selected consumers and checks; do not replace a failed or missing
distributed result with a passing aggregate. `make lean-check` remains the
local serial route throughout.

## Finite binary64 field interpretation

The binary64 checker interprets the sign, exponent and fraction fields of a
bounded 64-bit word as an exact rational with common denominator 2^1074. It
excludes exponent 2047, covers normal and subnormal values and identifies both
signed zeros. Acceptance binds the supplied positive-denominator rational to
that interpretation by cross multiplication; it does not require canonical
fractions. The optional Bökesjön point-age adapter can check the captured float
witnesses before accepting its existing point-accounting result.

The source of the bit word, Python and NumPy floating-point semantics, host
conversion to integer fields and rational pairs, executable identity and
scientific interpretation remain separate premises. These checks do not prove
language-level refinement or a floating-point computation error bound.

## Decoded series pairing check

This workspace specifies a finite relation over two lists of already-decoded
integer-pair keys and a proposed regional-position list. The intended statement
requires distinct keys, positive denominators, a mapping of the same length as
the local list, a permutation of every regional index, and equality of each
mapped key. The separate audit file restates that signature and includes
nonempty acceptance and refusal examples. The CI workflow is intended to build
with the exact Lean release archive specified there, run `leanchecker`, and
reject unapproved transitive axioms. A passing job and its logs are necessary
before claiming those checks ran; source text alone is not a proof receipt.

The Python integration is a CI-only shadow test. It wraps the private mapping
owner actually called by `run_lra_series`, checks that owner's exact returned
mapping with the freshly built executable, returns the same mapping, and
observes the regional rows consumed by the real numerical workflow. Ordinary
production calls do not invoke the checker and do not receive a verified status.
The test also checks malformed, swapped, missing and duplicate inputs. Its
standalone pair checker can accept distinct exact fractions that collapse to
the same binary64 number; production independently rejects duplicate binary64
coordinates in either table. The checker does not replace that admission rule.

The executable also requires each key to have a positive denominator and a
coprime numerator magnitude. Lean proves that two such canonical keys are
structurally equal exactly when their rational values agree by cross
multiplication. An unreduced key such as `2/6`, including when both rosters use
it, is refused. The underlying structural pairing predicate remains available
separately; the executable enforces the stronger contract.

The relation does not prove that Python's rational-to-pair conversion is
injective or canonical, that Python/JSON decoding refines the mathematical
inputs, that the Lean compiler or executable is correct, or that chronology,
units, biological identities or scientific assumptions match. Sequential
input capture is not an atomic caller snapshot. The selected toolchain archive
hash authenticates bytes against the recorded digest, not the toolchain's
provenance or every runner dependency. These remain separate trust boundaries;
this check is not a proof of the full LRA workflow or of scientific validity.

## Analytical LOVE count comparison

The count checker accepts two ordered lists of natural numbers and an exact
natural-number total. Its soundness statement says that acceptance implies the
lists are equal and both sums equal that total. The CI shadow test captures a supplied
integer-only analytical input row before the analytical LOVE `sample_counts` owner runs,
compares the owner's returned ordered integer-valued binary64 counts with that
capture, checks the taxon labels separately, and returns the original result to
LOVE. It includes a sample whose exact sum cannot be recovered from NumPy's
floating-point total, along with altered counts, total, order, length, boolean
and fractional inputs. This finite comparison does not establish a general
Python extraction theorem or validate all accepted LOVE samples.

Taxon identity and order checks, source capture, integer recovery, JSON decoding,
Lean compiler and executable, and the CI runner remain outside the theorem.
Fractional pollen weights are not modeled by this integer-only check. In
particular, the natural-number sum is not a guarantee about NumPy floating-point
summation or LOVE's numerical results. Production LOVE does not run this shadow
checker or acquire a verified status from it.

## Finite REVEALS panels

The finite-panel checker validates a nonempty ordered taxon axis, unique
identities, nonnegative integer counts, positive exact PPE and deposition
factors, and a positive shared weight total. Each exact weight and share must
satisfy its cross-multiplied response and closure equation. The checker admits
at most 64 taxa, 4,096-bit integer fields, and 262,144 input bytes; exceeding a
limit returns `resource_limit`, separately from a mathematically rejected
request. These are checker limits, not scientific exclusions.

The Lean development proves general member bounds, uniqueness of rational
shares by cross multiplication, permutation preservation of an admitted panel,
and preservation of its shares under common positive integer count scaling.
It also proves exact closure for every checker-accepted panel with positive,
possibly different share denominators. The proof encodes the finite sum as an
unreduced fraction whose numerator equals its positive denominator. This product
construction is a mathematical witness; the executable does not evaluate it,
and the product can exceed a single field's size limit. The scaling theorem is about the mathematical predicate: a scaled
request may exceed the executable's integer or byte limit. From the checked
factor equations, a
finite-sum theorem shows that closing exact forward contributions recovers the
input proportions, provided the forward values are supplied in a common
positive integer-denominator encoding. The proof does not construct that
encoding; the checked positive weights imply positive input count total.
The executable checks supplied exact values; source capture, binary64
conversion, ordered taxon names and chosen response factors remain the
bridge's responsibility.
No binary64 error bound or physical kernel validation follows.

The consumer bridge checks represented counts and factors against the actual
unrounded REVEALS consumer for the retained two-taxon Abborrtjärnen training
folds, with the separate singleton refusal preserved, and the three-taxon
Bökesjön host product under its retained source panel. It also checks a single
31-taxon author-example owner when the pinned private capsule is selected;
the capsule is read in place and not redistributed. These are exposed numerical
examples, not independent vegetation validation or authentication of historical
production. The generalized multiplicative-response L1 inequality and
exhaustive source-to-axis mismatch testing remain outside this checker delivery.

## Directional cancellation

`directionalCancellationCheck_sound` proves the signed, triangle and
cancellation relationships for nonnegative integer magnitudes. The source
shadow check scales exact rational positive and negative means from represented
LandClim group values and area weights to a common integer denominator, then
checks all retained nonempty band/group/transitions. The proof does not verify
the Python conversion, source closure, binary64 consumer, areas, taxonomy or
ecological interpretation; production does not run the checker.

The two-axis `weighted_cancellation_attribution` theorem extends the identity
to finite groups of weighted cell directions and separately expresses the
unequal-total correction. `normalized_and_signed` gives exact quotient
equivalence using a positive value scale, the sum of shared cell weights, and a
common ordered weight roster. `normalized_source_residual` links the pooled
signed residual to the original scaled taxon values. The
matched LandClim test supplies keyed source values and area weights and checks
cell/group and pooled signs with the existing directional executable. The
formal result does not prove the Python adapter, input identities, float
rounding, cell geometry or ecological interpretation.

## Two-taxon REVEALS normalization

`selectedShare_decreases_with_omitted_weight` proves a natural-number
cross-product ordering for a fixed positive selected weight and two ordered
omitted weights. The Bökesjön consumer test scales exact represented-input
rational weights to that domain and separately exercises the unrounded
Python implementation with a hypothetical added disjoint class. This does not
prove the binary64 computation, identify native omitted taxa, establish
landscape completeness or validate the model's physical assumptions.

The `sharedPPEDirection` theorem is an inequality equivalence over natural
cross-products. For rational deposition-adjusted weights on one ordered axis,
a common positive denominator scales all four weights to naturals without
changing the sign. The retained-source test constructs and checks this scaling;
shared strictly positive rational PPE factors can likewise be represented by
a common positive scaling of their numerators. Positive totals for both samples and fixed
deposition factors are required when interpreting this as normalized cover;
the algebraic inequality itself does not establish those premises. Applying it
in both directions also distinguishes ties. The Python tests exercise the
actual unrounded `reveals_cover` consumer with synthetic increasing,
decreasing, tied and zero-component cases and changed-parameter controls.
They are numerical checks, not a proof that binary64 evaluation refines the
theorem or a normalized rational implementation. A separate source-bound numerical control reads the retained ABB
two-taxon, fixed-geometry panel for 0–100 and 100–350 BP and checks the sign
using its represented factors and the actual Python consumer. It keeps the
source's point-age and panel assumptions; no chronology accuracy, deposition
physics, parameter applicability or ecological validity is established.

The two-taxon checker treats the input weights as natural numerators over a
shared positive denominator. Its statement proves that each represented share
is between zero and one, the share numerators sum to their positive denominator,
exchanging the two positions preserves admission, and a positive common scale
preserves each ratio by cross multiplication. Zero total and zero scale refuse.

A CI shadow test independently converts the binary64 pollen, PPE and deposition
values supplied to the actual `reveals_cover` normalization owner to exact
Python fractions, compares its unrounded output on both axes within a stated
absolute tolerance, and sends common-denominator numerators to the Lean checker.
The selected examples include finite weights whose floating-point sum overflows
and exercises the numerical fallback. This comparison covers only its selected
two-taxon examples; it does not prove
Python fraction conversion, taxon identity, the connection to original source
material, floating-point error bounds, the production logarithmic fallback, or
rounded REVEALS output. Production does not invoke the shadow checker. The
nonzero tolerance is a test threshold, not a certified error enclosure.

## Bokesjon source-bound reader check

The optional `bijux_pollenomics_dev.ci.formal.bokesjon_certificate` command
issues a separate point-age dependency receipt only after a same-worktree
formal build and audit receipt validate and the actual BÖKE reader accepts
the checker. It records the retained native bytes, protocol, BÖKE Python
sources, declared build configuration, checker binary and transitive owned
Lean imports as identified by Lean's dependency output. Verification compares
those inputs with a caller-retained receipt digest; an unrelated file outside
that scope does not itself invalidate it. Capture is sequential, not atomic.
Python and Lean libraries and toolchains, operating-system and dynamic-library
behavior, source provenance and decoding remain trusted. Other Python modules,
third-party packages, environment variables and unlisted filesystem or network
dependencies are not captured. The receipt does not
prove source authenticity, parsing or compiler correctness, or ecological
validity. A full formal gate and its selected consumer must pass to qualify a
new receipt; copying a receipt or hash alone is not such a qualification.

The proof job also generates the existing Bokesjon pooled Betula/Ulmus product,
forms a sidecar witness from its source-bound counts, ordered PPE and deposited
binary64 factors, and asks the existing product reader to reopen the product and
check the witness with the checker built in that job. The reader revalidates the
native source and product inventory, checks the rounded output against an exact
rational reference, and refuses changed source, axes, method, product or witness.
The digest supplied to the reader authenticates only against a digest the caller
has independently retained. The rounded comparison is numerical, not a proved
rounding enclosure.

The checker proves only the stated natural-number denominator and share
properties. JSON decoding, source capture, host code, Python-to-checker
conversion, binary execution and compiler remain outside that theorem. The
reader accepts a caller-supplied checker and does not authenticate its identity or
assign a proof-verified product status. The example is a conditional two-taxon
point-age panel, not full vegetation, scientific acceptance or a grant of
private-workbook rights.

The optional three-taxon reader check instead derives the three ordered count,
PPE and deposition inputs directly from the reopened product and revalidated
native source. It sends their exact represented rational weights and shares to
the caller's trusted three-taxon checker. It also compares each actual CSV
decimal with its corresponding exact share in Python, using an absolute
tolerance of 0.0005 + 0.0000000001, and rechecks source and product after the
checker returns. The theorem concerns exact rational normalization; it does not
prove the decimal tolerance, floating-point implementation, source truth,
deposition physics or scientific applicability. It does not authenticate the
supplied binary or confer a verified scientific status.

## Governed Bökesjön three-taxon panel

The existing Bökesjön certificate command can issue and reopen a governed
certificate for the public-only ancient three-taxon product. Generate that
product with the maintained sample-weighting command and its
`--three-taxon-panel` option. Use a current same-checkout formal gate build
and audit receipt. Set the platform's checker library path to the selected
build's `.lake/build/lib/lean`.

```sh
python -B -m bijux_pollenomics_dev.ci.formal.bokesjon_certificate issue-panel \
  --repository . --build "$formal_build" --product "$panel_directory" \
  --product-sha256 "$retained_manifest_sha256" --receipt "$receipt"

python -B -m bijux_pollenomics_dev.ci.formal.bokesjon_certificate verify-panel \
  --repository . --build "$formal_build" --product "$panel_directory" \
  --product-sha256 "$retained_manifest_sha256" --receipt "$receipt" \
  --expected-sha256 "$retained_receipt_sha256"
```

The published Neotoma part supplies 52 sample and analysis-unit identities.
The half-open interval `[2700, 3200)` selects 552419, 552422 and 552421 under
both exact decimal and represented binary64 ages. For a common additive
shift, the connected interval preserving all 52 decisions in both
representations is `[-23.3, 121.9)` cal BP. Its closed lower endpoint keeps
the youngest selected age in the window. At the open upper endpoint, the
oldest selected exact decimal age reaches 3200 and leaves the window.

The consumer reopens the product, verifies its retained manifest, and
reconstructs the declared request from the approved native source and
retained method policy. Lean checks the source roster cardinality, equality of
the selected owner keys and count owners, pooled panel observations, total
reported pollen and the represented factors and shares. The source supplies
570 Betula, 94 Fraxinus and 105 Ulmus grains within the reported total of
2,553. The emitted decimal panel values, 37.077%, 28.626% and 34.297%, must
match the exact represented-input shares within 0.0005000001 percentage
points. The named audit records the theorem's allowed transitive axioms. The
consumer fingerprints its fully elaborated type and scoped predicate
definitions for review when those propositions change.

The certificate is a conditional statement about the represented inputs
and reopened product. Acquisition and source interpretation, host parsing,
toolchain and operating-system behavior, age accuracy, deposition physics
and ecological validity remain outside its verification boundary. The
prior caller-trusted checker and historical evidence retain their original
scope. The panel uses the retained public Bökesjön Neotoma/EPD attribution.

## Bökesjön point-age membership

The point checker compares a supplied exact rational age with integer window
endpoints under the half-open rule, and refuses zero denominators or unordered
windows. The independent interval theorems characterize overlap and containment
for closed integer intervals against half-open integer windows. Their endpoint
examples are synthetic; reversed bounds do not satisfy the ordered-interval
premise. They do not turn a point estimate into an age interval or a probability.

The point command also accepts a nonempty batch of at most 256 requests. Its
distinct receipt is emitted only when every supplied decision passes; the batch
theorem carries the individual inside and outside guarantees to each member.
A canonical batch additionally supplies each signed integer as a sign and a
natural magnitude; negative zero is refused. Lean proves encoding and decoding
round-trip and binds each supplied representation and point decision in the
accepted batch. The Bökesjön consumer requires the distinct canonical receipt;
an older checker cannot silently satisfy that request. Legacy batches remain
accepted under their original receipt. Uniqueness concerns the decoded pair,
not JSON bytes or object shape; additional fields and duplicate-key handling
are not established by the theorem. The JSON parser, host encoding and
executable remain tested boundaries rather than proved correspondence.

The CI shadow reads the retained public Neotoma Bökesjön pollen dataset
54001 and uses its native audit owner for the 2700–3200 cal BP window. It checks
52 selected-chronology point dispositions, of which three are in the window;
both age bounds are absent for all 52 and remain unknown. It does not read the
KRAG dataset or the private workbook. Neotoma and the European Pollen Database,
Marie-José Gaillard-Lemdahl (pollen contributor), and Anna-Kari Trondman
(LANDCLIM chronology) are credited in the retained source card. The dataset's
[DataCite record](https://doi.org/10.21233/A5HN-WW50) states CC BY 4.0;
an [alternative record](https://doi.org/10.21233/0MSH-1A51) also carries a
Local Contexts Open to Collaboration notice. These notices are separate from
private-workbook rights and scientific acceptance.

The result checks only supplied point values and observed audit decisions. It
does not prove the source parser, chronological calibration, Python/JSON and
binary64-to-rational conversion, identity correspondence, source licensing
beyond the retained notices, or the Lean executable and runner. It supplies no
sample-age uncertainty interval, model law, or probability of membership.

The existing Bökesjön contribution reader and sample-weighting comparison can
also take a caller-supplied point checker. Before producing comparison products,
they bind all 52 ordered source owners, ages and audit dispositions to the
pinned source, check each point against the same half-open window, and recheck
the source and protocol after the checker runs. A refusal stops the checked
comparison. The unchecked path remains available. The caller trusts the checker
binary; this option does not authenticate it or assign a general verified
status to the products. The source decoding, roster completeness, chronology
model, unreported age bounds and ecological interpretation remain outside the
point theorem.

## Exact weight relation

The separate weighted checker accepts ordered natural counts, exact positive
rational representations of the supplied binary64 PPE and deposition factors,
and two candidate normalization numerators. Its theorem states that accepted
values have a positive total equal to the numerator sum and satisfy the
cross-product relation for `count / (PPE * deposition)`. This is the relation
used by the repository's REVEALS owner, which labels it Sugita 2007 B1; the
original paper equation has not been independently authenticated here. The
retained DISQOVER 0.9.14 reference bundle supplies separate numerical comparison.

The source-bound reader can call this second checker in addition to the
existing normalization checker. The caller supplies and trusts both executables;
the reader does not authenticate either binary. The same-job CI example is configured to pass
all four Bokesjon products through both checks. The theorem does not establish
the correctness of Python's conversion, JSON or binary execution, numerical
error bounds, source authenticity, ecological assumptions, or paper equivalence.

## Reported decimal residual

The optional decimal-residual checker compares each actual CSV decimal token
with the ideal two-taxon percentage represented by the checked weight ratio.
Its exact integer inequalities require the absolute difference to be at most
0.0005 percentage points, including both boundary ties. The intended same-job
example checks both axes in all four Bokesjon products. The reader requires
the separate weighted checker, but neither caller-supplied executable is
authenticated by the reader. This is a per-result residual bound, not a proof
of the underlying floating-point calculation, its rounding convention, kernel
integration, source authenticity or ecological accuracy. Python's decimal
token parsing and the executable/compiler remain outside the theorem.

The command also returns ordered verdicts for bounded batches. The verdict
theorem characterizes acceptance and refusal for each represented residual;
the reader requires one true verdict per supplied axis and rejects malformed
or incomplete receipts. Individual requests retain their original protocol.

## Finite shared-PPE direction

The finite direction checker evaluates exact integer-scaled count/deposition
components and strictly positive inverse-PPE weights on a nonempty ordered axis.
The executable checks both declared axis lists against unique row labels and
selects the focal row by name; the Lean sign theorems concern integer values,
not the meaning or authenticity of those labels. Their premises require
nonnegative components, positive weighted totals and weights, and a homogeneous
sign among focal cross products. They establish sufficient strict increasing or
decreasing cross-product inequalities, or equality when all terms vanish.
Mixed signs are reported unsupported: the theorems do not establish necessity,
construct opposite PPE vectors or bound the biological parameter domain.

A synthetic consumer test converts the exact Fraction inputs of the existing
Python classifier using one positive common component denominator and a separate
positive reciprocal-PPE denominator. It checks term correspondence, focal and
axis alignment, invalid axes and zero weights against the compiled checker. The
Python conversion, executable/compiler, source truth and binary64 model
execution remain outside these theorems. This is not ecological validation.

## Percentage nearest-even interval

The optional `reveals-nearest-even-checker` checks a nonnegative rational in
percentage units against a bounded integer number of thousandths. Its integer
interval includes an exact half-thousandth endpoint only for an even output.
The soundness and completeness statements concern this interval predicate;
they do not prove the Python parser, compiled executable, decimal serialization,
or floating-point rounding algorithm. The source-bound Bökesjön test checks
the retained CSV against both the ideal represented-input ratio and a fresh
pre-round binary64 value, with separate axis and input hash checks. This is a
per-witness correspondence, not a general floating-point or ecological result.
The caller supplies the executable; its custody remains a separate question.

## Three-owner resampling account

The separate owner-resampling checker checks a specified set of ten canonical
three-owner multisets, their ordered-draw multiplicities, pooled counts, exact
row percentages and weighted mean. The theorem exposes the roster and each
row relation together with the integer cross-product for the mean. The source
consumer can additionally send each row's weights to the weighted checker.
The CI exercise is configured to use the retained Bokesjon source and
same-job executables. Caller-supplied executables are not authenticated by the
consumer, and Python source decoding, binary execution, floating-point REVEALS,
and the relation between decoded source and mathematical inputs remain outside
these theorems. Uniform sampling of three owners from one core is a declared
working sensitivity, not an empirical uncertainty law or independent-site
bootstrap.

## Signed analytical LOVE equation

The signed equation checker treats a local weight and its positive total, the
regional correction vector's shared positive denominator and sum, and a rational
result as exact integers. Acceptance implies the expanded identity equivalent
to the DISQOVER 0.9.14 `lov` expression: local relative weight multiplied by
one plus the regional sum, minus the taxon's regional correction. It checks no
positivity constraint on the result; synthetic controls retain a negative value
and a value greater than one.

The CI-only shadow observes the actual deterministic `lov` consumer on the
bundled LOVE example, compares each unrounded axis against a separately computed
exact rational reference, and checks the retained C0019 R vector within the
existing absolute 1e-10 tolerance. It hashes the bundled DISQOVER 0.9.14 source
archive (GPL version 2 or later) and the retained vector, but does not rerun R
or authenticate the complete historical source/runtime bundle in that job.
The theorem does not prove source extraction, denominator construction,
Python/JSON conversion, floating-point error bounds, geometry, or scientific
validity. It does not clip or close the signed source output, and production
LOVE does not invoke the checker.

## Analytical LOVE ring gate

The ring gate checker proves that an accepted boolean agrees with a strict
comparison of two supplied nonnegative rationals with positive denominators.
The same-job shadow test is configured to use the actual analytical `run_love`
result from the bundled DISQOVER 0.9.14 example (GPL-2.0-or-later), its retained
C0023 source trace, and the serialized raw status table. The test encodes the
actual binary64 inner radius and the actual binary64 result of `diameter / 2`
as exact rationals. It checks equality at the boundary, rejects flipped flags,
and distinguishes zero-local-pollen refusal from a basin mask.

The theorem does not prove Python/JSON conversion, binary64 halving, ring or
taxon identity, source capture, the executable or compiler, physical geometry,
or biological interpretation. The Python test checks the axis and source-trace
correspondence separately; production LOVE does not call the checker. This is
the packaged example, not a Swedish basin reconstruction or ecological claim.

## Conditioned analytical LOVE draws

The finite-list conditioning checker accepts an ordered signed integer vector,
its componentwise nonnegative clamp, and the positive sum used as a common
rational denominator. Acceptance establishes the preserved axis, sum, positive
mass, and upper bounds; separate statements prove that the scalar clamp preserves
positive support and are idempotent; a list-level statement preserves accepted
numerators and their denominator on rechecking. The checked representation
describes exact rational closure, not a formal proof of the binary64
normalization algorithm. Synthetic controls include zero positive
mass and two draws for which conditioning before averaging differs from
conditioning their mean.

A CI-only shadow test observes the actual `run_love` conditioning owner on the
bundled DISQOVER example. It converts its retained signed binary64 draw components
to exact rationals, checks each supported valid vector with the newly built
checker, and compares the resulting conditioned floats within absolute 1e-12.
It verifies raw draw preservation and tests numerical reconditioning; that
numerical tolerance is not a certified floating-point error enclosure. The
checker does not prove Python/JSON encoding, input identity, ring admission,
statistical independence, scientific validity, or the Lean executable and
runner. Production does not invoke this shadow checker, and no Swedish
empirical result follows from the bundled example.

## Conditioned LOVE draw accounting

The draw-accounting checker treats a successful ring's statuses as finite
codes: valid and zero-positive-mass for supported rings, or unsupported for
masked rings. Its accepted statement requires the emitted counts to match the
supplied statuses, a positive surviving count for supported rings, and attempted
draws to equal valid plus failed. The configured CI shadow compares the actual
`run_love` status and accounting tables with their serialized CSV and manifest,
then invokes the checker; it separately injects a synthetic one-survivor case
and checks the unavailable sample covariance. Nonfinite, lost-support and
all-zero populations are tested as refusals, not successful accounting rows.

The checker does not prove the classification of source draws, Python/CSV
decoding, ring identity, numerical covariance, the executable or compiler, or
scientific validity. The source fixture is the bundled GPL-2.0-or-later LOVE
example, not a Swedish field result. Production LOVE does not invoke this
CI-only shadow checker.

### Retained LOVE covariance witnesses

The CI-only covariance checker accepts three integer-encoded retained draw
rows, a signed integer weight vector and the full ordered covariance numerator
matrix. It checks all matrix entries and the equality of that vector's quadratic
form to a sum of three squares. The audited theorem derives nonnegativity for
each accepted witness; it does not prove a universal floating-point PSD result.

The bridge observes the real LOVE covariance owner, preserving its returned
result, and compares each output entry with the independently reconstructed
exact dyadic value rounded to binary64. Draw capture, axis labels, conversion,
JSON and executable behavior are outside the theorem. The three-draw fixture
is not a general statement about any number of draws. Stored floating-point
compositions need not sum to exactly one, so no exact covariance row-sum or
positive-semidefinite claim is made for the rounded output matrix.

The separate finite-population Gram construction covers any finite ordered
draw and taxon axes. For integer-encoded retained rows `x`, it centers each
component as `n*x - sum(x)` and forms the full Gram numerator. The audited
theorem proves symmetry, nonnegative diagonal and a nonnegative quadratic
form for every integer weight vector. Exact common-scale per-draw closure
implies zero row and column sums of this numerator. Sample and population
covariance use different positive denominators: respectively
`n²(n−1)scale²` and `n³scale²`; the sample form requires at least two rows.

The compiled checker compares all supplied entries and the declared denominator
with that exact construction. A synthetic bridge exercises the actual LOVE
conditioner and covariance owner on two, three and four retained draws, plus
a separate 31-taxon, four-draw panel. The existing larger-panel test exercises
the 1,000-draw consumer; it is not itself a 1,000-draw invocation of this
checker. The direct checker recomputes centered totals and is not qualified
as an efficient large-panel service. Invalid or resource-refused draws are
not treated as observations. These are represented-input statements; binary64
rounding can break exact closure or PSD in emitted matrices, and numerical
refusals remain unresolved. No sampling-law or ecological claim follows.

`Pollenomics.PairedRadius` proves the integer common-scale paired contrast
identity and the selection-shift identity. The paired LOVE source test sends
the represented common-draw joint matrix and contrast to the existing finite
Gram checker. The host owns repeat identity, selection and encoding; these
algebraic theorems are not themselves a runtime proof of that host.
For a fixed finite paired population, expansion of the centered squared
contrast gives `Var(X - Y) = Var(X) + Var(Y) - 2 Cov(X, Y)` using one
consistent population or sample denominator. With fixed marginal populations,
positive, zero and negative covariance respectively reduce, preserve or
increase contrast variance relative to the independent coupling. The paired
radius tests exercise these three exact four-draw designs, and an actual LOVE
fixture checks retained repeat identities. Equal seeds do not establish equal
scientific draws when the consumers advance their random streams differently;
the tests include such a mismatch. These finite examples do not establish the
sampling law or the ecological accuracy of the reconstruction.

The following mathematical extension uses the integer-weight result proved by
`Pollenomics.FiniteCovariance.finiteCovariance_psd`; it is not itself
formalized in Lean. Let `G` be the finite exact integer Gram numerator and
`q` a rational weight vector. Choose a positive common denominator `D` and an
integer vector `z` with `q = z/D`. Then `qᵀGq = (zᵀGz)/D² ≥ 0` by the Lean
integer result. For an arbitrary real weight vector `w`, choose a sequence of
rational vectors converging componentwise to `w`. The quadratic form is a
finite polynomial in those components and therefore continuous, so `wᵀGw`
is the limit of nonnegative rational quadratic forms and is nonnegative.
Dividing `G` by either declared positive covariance denominator preserves
the inequality. This argument concerns the exact rational matrix; independently
rounding its entries to binary64 can destroy positive semidefiniteness and
needs a separate numerical qualification.

The bridge checks the returned label order for its synthetic taxon axis and
retained-draw selection; it does not authenticate source taxon identity, and
Lean accepts unlabeled integer arrays.

## Fixed-candidate LOVE optimizer comparison

The hosted job also runs the current `LOVEoptim` consumer with the retained
DISQOVER 0.9.14 example and the two candidates used in the archived R C0024
replay. It compares the complete result, missing-value mask and selected ring
gate with the pinned capture, and compares the objective with C0022. The test
observes the selected candidate before rounding and checks its exact encoded
closure using the same-job conditioning checker. A changed terrestrial gate,
reversed candidate axis and zero candidate are separate adverse controls.

The R and Python runs use fixed candidates; the comparison does not establish a
global optimum, full differential-evolution parity, or a floating-point error
bound. The `tf` zero candidate is nonfinite; this does not assert all zero-input
paths use the same refusal. Numerical comparison is tolerance-based and source
identity, floating-point conversion, rounding and optimizer implementation are
outside the conditioning theorem. This source example is not a Swedish field
result.

### Homogeneous forward deposition witness

For one ordered taxon axis and one ordered ring axis, the exact witness uses
`regional[t] + cover[t] × PPE[t] × Σ(kernel[r,t] × terrestrial[r])` as each
taxon numerator. Regional deposition is already PPE-weighted; it is not
multiplied by PPE again. The checker admits nonnegative integer inputs, positive
PPE, nonempty uniquely named axes with matching kernel lengths, and a positive
sum of the supplied numerators. Its audited theorem binds the numerator vector
to that equation, preserves one numerator per taxon and makes their sum the
positive common denominator. A zero terrestrial weight or zero kernel
contributes zero local mass. Thus the exact rational numerators divided by that
denominator are nonnegative and close to one. The executable imposes no input-size
or integer-size bounds; use it for trusted local fixtures, not as an
untrusted-input service.

The CI shadow captures the actual homogeneous arithmetic used by the retained
C0024 fixed-candidate run. It encodes each represented binary64 cover, PPE,
kernel and terrestrial weight at a common positive integer scale `S`, and the
already weighted regional input at `S⁴`, the same scale as the four-factor
local products. An independent Fraction calculation checks this construction;
the pinned source JSON supplies the ordered labels outside Lean. The checker
does not authenticate their meaning or prove the Python conversion, arithmetic,
serialization, binary64 error or physical kernel. The numeric comparison is
tolerance-based, and the 620 retained output values remain an R replay
comparison, not a theorem about floating-point execution or optimization.

The source-compatible C0024 path retains some terrestrial ratios above one.
Those calls remain in the nonnegative exact algebra witness, while the public
`forward_deposition` profile refuses them; only inputs within its `[0,1]`
terrestrial admission are compared through that public consumer. Such ratios
do not become physically valid merely because the algebra accepts them.

The separate retained GPM ring-support account already records the conditional
zero-shell, equal-cover source proof: 39 request aliases and 675 saved value
projections, with zero new forward or optimizer calls. The compact report is
checked by its pinned digest; an optional external detailed-trace check also
binds the retained ordered cover axes and regional-input digests; those digest
strings do not recover the regional vectors. Those
projections are not new predictions. Neither this proof nor that source-derived
zero-shell equivalence establishes physical RSAP, kernel accuracy, ecological
validity, optimizer convergence or global optimality.

The regional-correction check applies to the three supported rings of the
retained C0023 analytical LOVE example. The test observes the regional cover
and correction delivered to the actual local arithmetic and uses the emitted
local and regional kernel arrays on the same taxon axis. It compares those
binary64 values with exact rational products and records only whether their
observed residuals satisfy the test thresholds. The Lean checker, when the
intended CI-built executable is supplied, checks the positive sum of supplied
nonnegative local terms and each exact ratio by cross multiplication. It does
not establish a floating-point error enclosure, certify the physical kernel,
or authenticate a caller-provided checker executable. The exact products are
constructed by the Python test; the checker does not independently verify the
source values or that construction.

## Bökesjön owner-resampling population variance

The extended owner-resampling checker retains the existing roster, row and
weighted-mean premises and checks the emitted population variance by exact
integer cross multiplication. The consumer requires a distinct acceptance
response for this extended mode; the mean-only legacy response cannot certify
the variance. This statement concerns the 27 declared equally weighted ordered
owner draws and the supplied exact fractions. It does not prove the assumed
working law, source authentication, floating-point conversion, a random-number
generator, the separately reported 256-draw sample variance, or ecological
uncertainty. The caller supplies and trusts the checker executable.

## Bökesjön rational PPE-box bounds

The optional PPE-box checker binds each emitted corner fraction to supplied
native counts, represented deposition factors and represented PPE endpoints.
Its theorem derives lower and upper share inequalities for every positive
rational point in the box, with independently chosen denominators for the
three PPE values. The checker is invoked separately for each cyclic taxon axis.
The source reader checks the source and reopened products; the caller must
trust the checker executable. The theorem does not authenticate source parsing,
prove host floating-point error bounds or establish probability, chronology,
basin validity or ecological interpretation. Marginal extrema for different
axes need not be jointly attainable.

The checker can also classify a nonempty batch of at most 256 represented
boxes. Each ordered Boolean verdict is proved equivalent to the corresponding
box relation; a successful batch receipt does not mean every verdict is true.
The adapter checks the receipt kind, cardinality and Boolean types. The
existing per-axis product checks and source custody assumptions remain separate.

The `marginal-window-checker` checks a closed rational interval against a
half-open integer window after an exact common-denominator scaling. Its
`marginalWindowCheck_sound` theorem binds accepted Boolean overlap dispositions
to the stated inequalities, assuming a positive denominator, ordered bounds
and an ordered window. The KRAG chronology 13366 shadow test matches all 96
pinned source owners to the existing numerical consumer: 12 overlap, 84 lie
outside, and four have selected point ages in the window. The source bounds,
calendar and corpus identity remain assumptions; the check does not establish
a probability, joint age realization, valid age-depth model or source truth.

A bounded batch of at most 256 requests returns one ordered Boolean verdict
per represented disposition. The exact-verdict theorem relates both true and
false outcomes to the same individual check. A successful batch receipt means
classification completed; it does not mean every disposition was accepted.

The `se-triangle-checker` checks exact nonnegative ET/ST/OL standard-error
literals and a hypothetical common absolute ±epsilon. The theorem
`triangle_envelope_iff` proves the three `deficit ≤ 3ε` conditions equivalent
to the existence of nonnegative triangle-compatible lengths on a grid with
one-third the input scale. The retained Swedish consumer supplies exact
representations and preserves all 650 eligible and refused records. This is
an arithmetic witness for the stated triangle constraint, not a derivation of
that constraint from centered vectors, a joint covariance reconstruction, an
inference of source rounding, or a proof of ecological validity.

The `love-finite-diagonal-checker` checks the integer centered-square numerator
and positive sample denominator for an arbitrary finite list of represented
binary64 draws with a shared exact denominator. `finiteDiagonalCheck_sound`
proves that an accepted numerator is nonnegative; a source test connects it
to three serialized diagonal entries of a synthetic 31-taxon, 1,000-draw
conditioned LOVE run. Conversion to the emitted float is checked separately
against a correctly rounded Python rational. The result does not prove
cross-covariance symmetry, general matrix positive semidefiniteness or exact
binary64 closure, nor validate the source data or model assumptions.

The `conditional-union-checker` checks per-owner known cereal-category counts,
omissions, declared disjoint-owner premise and aggregate bounds. The
`conditionalUnion_bounds` theorem derives the two-category interval from the
finite-cardinality identity and intersection limits; `omittedCategory_unbounded`
shows why an omitted category supplies no finite upper bound, and
`disjointOwner_lower_sum` adds pointwise lower bounds over the same owner axis.
The checker accepts any unique positive owner IDs; the pinned Python reader and
source test bind them to the four selected KRAG owners. These
are conditional set-count claims: the check does not establish biological grain
identity, shared counting universes, disjoint ownership or a pollen denominator.

For a fully reported pair, `ConditionalUnionSharp` constructs distinct finite
category sets for every integer between `max(a, b)` and `a + b`. The overlap
witness has exactly `a + b − union` members, and the construction is connected
to the checker's accepted complete-row bounds. For fully reported owner rows,
the sum of owner-specific lower bounds is at least the lower bound obtained
after pooling category counts; it can be strictly larger. The retained KRAG
complete rows exercise the construction with their source-bound counts. These
are conditional witnesses, not claims that particular grains or disjoint owner
universes have been observed; omitted categories retain their unbounded upper
limit. An optional finite-owner request also accepts a declared capacity and
candidate union count for a selected fully reported owner. Lean proves that an
accepted target has constructive category witnesses within that capacity. The
KRAG source reader can check this hypothetical scenario, but does not measure
the finite capacity or prove that owners represent disjoint grains. The host,
JSON/runtime bridge and supplied executable remain separate trust boundaries.

### Author-cell disposition ledger

`disposition-checker` shadows a finite source roster with a priority-ordered
missing, outside-window, excluded, unmapped, unparameterized and retained
classification. Its conservation theorem sums exact nonnegative integer counts;
missing values carry no assumed count and remain distinct from observed zero.
The author-preparation replay binds records to source-cell identities in the
host and supplies batches of at most 200 records to the checker. The executable
does not itself impose an input-size or integer-size limit. The checker verifies the
supplied ordered numeric identities, amounts, categories and bucket masses; it
does not authenticate source files, mappings, identity encoding or the actual
production consumer. The replay verifies its pinned source assets separately.
This does not establish a missing-count bound or certify other source cohorts.

An optional priority comparison checks a second per-record ledger and bucket
mass after exchanging only the outside-window and exclusion rule order. The
retained category is unchanged for each represented record, and both bucket
vectors conserve represented mass. Separate predicate totals include every
record satisfying each flag; these totals may overlap and must not be summed
as a partition. A missing amount contributes zero represented mass to these
arithmetic sums, but its unknown value is not an observed zero. The alternate
order is a hypothetical sensitivity comparison, not a change to the production
policy. The 17-site source replay requires the pinned author-reference capsule;
hosted tests without that optional capsule cover synthetic inputs only.

## Exact calibration-curve brackets

The linear bracket checker accepts already-decoded integers on a common positive
scale. Acceptance establishes ordered enclosing endpoints and the exact
cross-multiplied linear interpolation equations for both curve mean and curve
uncertainty. Its CI shadow test calls the separately named bracketing observer,
converts each returned rational witness to a common scale, and challenges both
columns and the interval. When the pinned IntCal20 source is supplied, the same
consumer check includes actual source rows; otherwise CI exercises synthetic
rows. Ordinary observation calls do not invoke the checker.

This statement does not authenticate curve bytes, prove that the selected rows
are adjacent in the input table, establish the Python fraction encoding, prove
the native rbacon operator or logarithm, or validate any age posterior or field
interpretation. The Python loader separately binds its one captured table to the
pinned SHA-256 and checks ordered rows. Sequential capture is not an atomic
filesystem transaction. Source identity, compiled checker execution and
scientific interpretation remain distinct claims.

A separate adjacent-bracket checker accepts a represented ordered axis, selected
index, endpoints and point. It checks strict ordering, neighboring indices and
the right-interval convention at interior knots, with the last knot assigned to
the last interval. Lean proves the checked pair is unique under that convention.
The optional Python adapter checks the observer result before returning it; the
curve, checker identity and rational-to-integer encoding remain caller premises.

The combined calibration adapter additionally calls the linear checker and checks
the returned interpolation weight. For represented values, Lean proves the
linear equations determine unique outputs, each output lies between its two
endpoint values, nonnegative endpoint uncertainties yield nonnegative output,
and both endpoint values are recovered exactly. These are conditional algebraic
properties; they do not identify the native rbacon operator or prove the Python
encoding and checker executables correct.
CI uses synthetic data unless the separately supplied pinned curve is available.
This does not prove the Python search implementation, interpolation columns,
native rbacon behavior or any empirical chronology.

## Joint integer depth gaps

`depth-gap-checker` consumes closed integer-BP bands in declared depth order,
a schedule, an integer gap and a pair of indices. The audited equivalence proves
that a schedule exists exactly when every lower-to-later-upper pair bound holds.
The checked certificate supplies both a feasible schedule and a pair refuting
the next integer gap. Its theorem establishes maximality for those represented
bands, conditional on their ordering and input identity. It does not validate
source chronology, independence of bands, accumulation dynamics, or an event.

The `depthSlope_feasible_iff_bounds` theorem proves that, for a fixed rational
slope and exactly represented offsets at a common positive scale, the pairwise
lower and upper slope bounds are equivalent to a shared feasible intercept.

`depth-affine-checker` verifies a supplied nonnegative rational slope and an
intercept against each represented band. It checks each source depth and slope
product by integer cross multiplication at a shared positive scale. The audited
fixed-slope theorem proves that an intercept exists exactly when all adjusted
lower-to-upper cross-bounds hold. A separate `depth-conflict-checker` verifies a pair of incompatible bounds
from four source bands and rules out every represented rational slope and
intercept on those bands. Neither checker authenticates the input source or
claims that a constant rate is physically or historically correct.

`depth-order-checker` binds an increasing-index chain of strictly separated
closed bands to a tick set meeting every band. The audited hitting theorem bounds
any separated subcollection by the tick count; equal chain and tick counts
therefore certify maximality. A separate theorem equates strict separation of
valid bands with strict age order under every independent choice from those
bands. These finite statements do not identify ecological events or authenticate
the source chronology.

## Finite radial refinement

`spatial-refinement-checker` checks a nonempty list of child intervals under
exact nonnegative integer masses and common mass and bound scales. Each child
interval must be contained in its parent and the child masses must sum to the
parent mass. The audited finite-list theorems show that the corresponding
weighted lower bound cannot decrease and the upper bound cannot increase.
The host supplies the exact scaling and must separately establish that each
interval encloses its radial field and that the input masses are exact. This
does not certify quadrature error, continuous angular monotonicity or a real
shoreline.

## Deepest detection under independent missing cells

`deepest-detection-checker` checks the unrestricted binary-completion result
for a deepest-first sequence of reported positives, reported zeros and unknown
cells. The audited theorem proves that its candidate list is exactly the set of
first detections attainable by finite independent completions; a separate
index theorem distinguishes a real sample index from the no-detection sentinel.
The host supplies source identity, ordering and input states. This result is a
conditional depth statistic, not a dated or accepted ecological event. Optional
external cardinality constraints in the host are outside this checker theorem.

## Joint modeled cover maxima

The joint-cover checker certifies an exact common-weight primal mixture and a
dual lower bound for every supplied cell. The audited theorem shows that any
nonnegative common weighting of those represented deficit pairs has worst
deficit at least the bound; a checked attaining mixture is therefore minimax.
The host owns source identity, decimal-to-integer scaling, cell roster, marginal
maxima and the separate pure-cell bound. OL and AL are nested modeled metrics;
they must use the same mixture weights. A mixture is a mathematical relaxation,
not an area-weighted country mean or independent vegetation observation.


`joint-cover-checker` also verifies that the declared pure-cell shortfall is
attained by a represented cell and no represented cell has a lower shortfall.
This finite exact-integer certificate depends on the host supplying the source
roster and exact common scaling; it does not establish source validity. The
internal checker accepts only canonical compact JSON with exactly one weight per
cell; unexpected fields and duplicate object keys are refused. Its paired
Python consumer supplies that encoding.

## SEAD discrete interval support

`sead-window-checker` separately checks the returned intersections of supplied
closed phases with a signed integer BP window. Its audited theorem proves that
every reported tick is in both the window and source phase support, and that no
such tick is lost. The site reader requires the interval-set checker as well;
source identity, host encoding, count arithmetic and checker custody remain
outside these proofs.

`sead-intervals-checker` checks proposed phases against the coalescing fold for
sorted, valid, nonnegative integer BP intervals. The audited theorem states
that accepted phases preserve support in every closed integer window, are
sorted and valid with positive gaps, and are the unique sorted valid family
with positive gaps having the same discrete support.
The retained-source consumer can invoke the checker on its actual claim bounds
and computed phases; the host remains responsible for source identity,
sorting, JSON decoding and passing the intended checker executable. The test
checks all retained sites and refuses a hull that fills the gap at site 3840.
`sead-gap-cardinality-checker` separately checks the reported gap intervals and
the support, gap and enclosing-span counts for valid separated phases. Its
audited theorem constructs duplicate-free integer-label lists for support and
gaps and proves their lengths add to the span. The retained-source consumer
can run both checkers on the same site roster. The host remains responsible
for source parsing, finite input encoding and checker selection. Neither theorem
establishes continuous occupation, source authenticity or scientific admission.

`sead-claim-cover-checker` checks a selected subfamily against the original
interval roster and coalesced phases. Distinct witness ticks are each supported
and no source interval can cover two witnesses. The audited theorem proves
that the selected intervals preserve the entire represented support and no
source subfamily covering it can have fewer claims. The host binds source claim
identities to intervals and verifies the selected identities are distinct. The
retained site reader can expose selected claim IDs and witness BP ticks when a
trusted checker is supplied. This is a minimum count for the represented
integer support, not a unique cover, independent evidence, occupation, or
proof that the underlying dates are scientifically admissible.

`sead-cover-necessity-checker` distinguishes a claim present in every minimum
cover from one with an equally small alternative. It checks either a lost year
or a strictly larger minimum cover after removal as a necessity certificate;
for an optional claim it checks an equally small source-bound alternative. At
retained site 4064, one claim has no exclusive year but every minimum cover
needs it: removing it increases the minimum from eight claims to nine. The
host binds integer IDs to captured claim identities and constructs the
certificates. These results describe discrete source support, not occupation or
source authenticity.

`sead-claim-withdrawal-checker` verifies whether each supplied integer BP year
survives every withdrawal of at most the stated number of distinct supporting
claims. Its audited equivalence compares that budget with the number of
supporter IDs; for a vulnerable year a second theorem supplies the supporter
set itself as a bounded removal witness. The host binds those IDs and interval
bounds to the complete retained source roster. The site reader can show robust
and vulnerable phases and a separate claim-ID witness for each vulnerable year.
These are pointwise results: separate witnesses need not form one withdrawal
that removes every vulnerable year. They do not establish source authenticity,
continuous occupation, a hiatus or scientific admission.

`sead-joint-withdrawal-checker` instead checks the maximum loss produced by
one common source-claim withdrawal set. It enumerates every roster sublist up
to a budget of two, checks an attaining set and the lost-year list, and proves
that no arbitrary withdrawal within the budget loses more represented years.
It reuses supporter rows and excludes years with more supporters than the
budget; a proof shows that this preserves the loss of every allowed withdrawal.
The checked coalesced phases enumerate each supported year exactly once; the
pointwise count is kept separate. Work, roster size and support size are bounded
and larger cases are refused. At retained site 4064, two withdrawn claims can
remove at most three years even though eleven years are individually vulnerable.
The host binds source claim IDs and supplies the checker; this remains a claim
about recorded support, not occupation, a hiatus or source authenticity.

The retained population account attempts every eligible site and submits the
tractable certificates in one batch. For a budget of two it checks all 370
sites with eligible claims and records 1,699 sites without eligible claims.
Among the checked sites, 221 have
more individually vulnerable years than the maximum lost to one common
withdrawal. At site 4098, the maximum is 285 lost years and 301 years are
individually vulnerable. These counts apply to the pinned retained source;
other inputs above the work limit remain refused.
The host retains a five-million-unit capture bound and admits at most
25 million estimated enumeration units; these are resource guards, not a
guarantee of runtime on every machine.

`sead-phase-split-checker` checks each retained phase against the same source
interval inventory and determines whether a joint claim withdrawal can leave
surviving supported years on both sides of a missing interior year. When this
is possible, the audited theorem proves both an attaining withdrawal and a
lower bound on the number of claims required; when it is impossible, a second
theorem rules out every withdrawal. The host binds the integer identifiers to
distinct source claims and preserves the complete phase roster. A missing year
means loss of represented record support, not an inferred settlement hiatus,
continuous occupation or scientific admission of a date.

`sead-single-split-checker` checks the complete classification of source claims
whose individual withdrawal splits each retained phase. Its audited theorem
states that a selected claim is exactly the sole supporter of an interior year
with surviving support on both sides, and checks that no source claim is omitted
or invented. The host binds integer IDs to distinct source claims and recomputes
the reported remaining-year counts; the theorem does not prove those counts.
Deleting a whole phase or an exposed endpoint alone is not a split. This remains
a statement about recorded integer BP support, not a settlement hiatus or
scientific admission of any source date.

`sead-coverage-credit-checker` validates the existing equal-share source-claim
account using one positive integer denominator per site. It constructs each
represented year's distinct supporters from the source interval roster, checks
that each supporter receives the same exact share, and proves that the total
credit is the number of supported integer years. A second theorem proves the
per-year shares are unique among nonnegative allocations encoded with that
same denominator when off-support credit is zero, supporter shares are equal,
and the per-year total is one. The host binds source IDs and exact fractions;
this does not establish uniqueness for arbitrary real-valued allocations,
source authenticity, event probability or dating precision. The tagged bounds
mode checks each claim's exclusive-year lower bound and supported-year upper
bound for arbitrary nonnegative per-year allocations in the same denominator.
It constructs an attaining allocation for each bound and claim separately;
those witnesses need not be simultaneous across claims. A grouped-credit
checker also binds interval multiplicities to the distinct source roster: the
modeled supporter counts, individual credits and grouped totals agree with the
expanded roster. A separate theorem sums actual same-bound source IDs; the host
supplies source identities, exact fractions and group membership; the proof does not authenticate the source or assign event probability.

## Conditional SEAD one-sided support

The SEAD From support lemmas establish the order-reversing AD-to-BP conversion
and exact intersection of a closed integer phase with the half-line at or below
the converted bound. The checker validates supplied phase flags; the host owns
source parsing, phase provenance and aggregation. Inclusive From semantics
remain a provider-review premise: the result is a conditional exclusion screen,
not an admitted event or a bounded date. Empty input stays empty and negative
BP values are not capped. The checker does not prove the coalescing, claim
withdrawal or allocation algorithms.

## Conditional distance-interval candidates

The distance-interval checker proves possible nearest candidates and necessarily
unique minima for nonempty, uniquely identified lists of nonnegative closed
integer intervals. A candidate can tie for the minimum exactly when its lower
endpoint is no greater than every rival's upper endpoint; it is uniquely minimal
in every completion exactly when its upper endpoint is strictly below every
rival's lower endpoint. Rival order does not affect either result. The proof
assumes independently selectable interval values and checks the supplied roster;
it does not establish that any real-world distance lies within its interval.

The Swedish source consumer applies three illustrative independent perturbations
of the existing computed point-label distances: zero, ±1 metre and ±1 kilometre.
It encloses each represented binary64 result outward in integer micrometres and
uses the pinned source-point roster. This outward rounding can make the possible
candidate set larger than the corresponding exact real-valued scenario. Of 68 evaluated sites, 62 have a necessarily
unique lead in the first two scenarios and 58 in the last; nine sites without
point geometry remain unevaluated. Site 28857 retains HOLK, KALV and TRAL in
each scenario; sites 28860, 28871, 30418 and 3104 gain additional candidates
only in the kilometre scenario. These perturbations are sensitivity scenarios,
not measured coordinate errors. Source identity, distance calculation, rounding
into intervals, geographic uncertainty and core identity remain host assumptions.
No pollen sample or radius transfer is admitted.

With a gate-owned Lean build, reproduce the checked result as an artifact:

```sh
PYTHONPATH=packages/bijux-pollenomics-dev/src python -m \
  bijux_pollenomics_dev.source_completion.neotoma.landclim_distance_sensitivity \
  --repository . --checker "$LEAN_BUILD_ROOT/.lake/build/bin/distance-intervals-checker" \
  > artifacts/landclim-distance-sensitivity.json
```

## Source-point coincidence

The point-coincidence checker verifies, for each supplied integer-coordinate
roster, that the reported identities are exactly those whose represented
point equals the target and that identities are unique. It also proves that
permuting the roster preserves the selected records. A separate conditional
lemma gives minimality for an arbitrary nonnegative, self-zero integer-valued
distance; it does not establish properties of the host's haversine code.

The Swedish source consumer encodes the pinned workbook and Neotoma point
labels as exact multiples of 10^-15 degrees, refusing values that cannot be
encoded exactly. It submits the 68 selected point geometries against 84
published sequences; nine sites without points remain unevaluated. The host
owns source identity, decimal decoding, roster selection and the supplied
checker binary. Equal represented labels do not establish common physical
locations or cores, coordinate precision, geographic uncertainty or pollen
transfer authority.

## Neotoma signed optional age extrema

The optional-age checker validates the represented minimum youngest and maximum
oldest endpoints within each supplied source-unit group. Missing endpoints remain
missing, and zero and negative values are ordinary distinct signed values.
For a represented group containing zero, the youngest is zero exactly when
no present younger endpoint is negative. The test maps finite binary64 values
to exact common-scale integers and checks the actual age-range consumer against
the pinned retained source; parsing, grouping and numerical encoding remain
host responsibilities. A display envelope is not continuous occupation,
source authentication, or an age system conversion.

## Conditional deepest-detection counts

`deepest-cardinality-checker` verifies the finite candidate set under an
explicit minimum and maximum number of positive unknown cells. The audited
theorems prove both that every reported outcome is attainable and that every
completion satisfying those bounds is reported, including no detection. The
checker admits at most 200 source cells. These are counts of positive cells, not
NISP grain totals. The caller must independently justify the bounds and source
identity; no retained Neotoma total or dating/event interpretation is inferred.


## Conditional finite moment screening

The finite-moment checker validates the represented gap, variance, exact mass
bound and strict 95% cutoff used by an opt-in AADR date-field screen. The
associated theorem covers finite equally weighted centered atoms, which can
represent finite rational masses by repetition, under a stated variance bound.
The host supplies source decoding, tolerance, orientation and checker binary;
the theorem does not establish a general probability-measure result, a common
law, source interval coverage, provider semantics or chronology admission.

## Finite rational depth-slope intervals

The rational-bounds checker builds every ordered-depth pair from the supplied
row roster and checks exact depth scaling and the extremal slope bounds. Its
audited theorem connects the result to existence of a nonnegative rational
slope and a common intercept for all represented bands; tied depths, invalid
bands and incorrect scaling are refused. The host checks the actual endpoint
intercepts returned by the maintained slope consumer. The checker admits at
most 141 rows. Source identity, the selection of comparable claims and exact
decoding remain host responsibilities. This does not authenticate source dates
or establish a physical accumulation rate.


## Finite common angular masks

The angular-mask checker validates exact common-mass allocations and a dual
threshold for finite sector coefficients. The audited theorems show that a
checked allocation maximizes the represented weighted sum against every
capacity-respecting allocation with the same total, and that negating the
coefficients gives the minimum. Positive exact mass refinements preserve the
certificate; the executable admits at most 1,024 sectors. The host supplies
exact integer scaling, source geometry and combined signed coefficients; no
common shoreline,
area-to-transport conversion, continuous-angle or disk-wide claim follows.

A capacity-conserving split into children with the same signed coefficient
preserves the finite mask's attainable selected masses and scores. The
`AngularPartition` theorems construct child allocations from feasible parents,
aggregate arbitrary feasible child plans, and connect both sides to the
`AngularMask` mass and score definitions. Integer masses represent finite exact
rational inputs under a shared scale; equal coefficients and capacity sums are
premises. Exact consumer controls cover partial selections, zero capacities,
repeated coefficients and a duplicated-capacity counterexample. This does not
establish a continuous field approximation or a Python-to-Lean refinement.

For unequal child coefficients, `AngularInterval` retains one shared selected
mass and encloses its score using lower and upper coefficients and conserved
capacity. A selected allocation reaches either endpoint exactly when every
positive selected amount has that endpoint coefficient. Proportional selection
satisfies a separate capacity-weighted identity; arbitrary selection need not.
Exact consumer controls include a two-sector counterexample and retained BÖKE
bearings, where averaging collapses a strictly wider feasible range. These are
finite-model statements, not a continuous-field or ecological validation.

For a finite weighted simplex law, `PairwiseCovariance` bounds the covariance
of two nonnegative components by their means. Its integer-scaled numerator
statement covers nonzero combined mean; a separate theorem covers zero means.
Two admitted finite laws attain the respective endpoints. Normalizing requires
positive total weight and coordinate scale, and the range is a two-component
projection: fixed additional moments can narrow it, and independent pairwise
bounds do not establish a jointly realizable covariance matrix. An exact
consumer control shows that Gram-length feasibility alone does not imply the
simplex bound; it does not interpret archived uncertainty as population SD.

For finite angular masks with a declared coefficient error, `AngularRobustness`
bounds score changes by error times retained mass and bounds the regret of
originally certified maxima and minima by twice that quantity. A separate
optimum-value result assumes the comparison allocation is optimal under the
perturbed coefficients; strict coefficient gaps survive when they exceed twice
the error. Normalized bounds require positive retained mass. Exact consumer
controls include signed coefficients, partial masks and retained BÖKE geometry,
but their error budget is synthetic and no physical uncertainty is inferred.

`AngularRatio` applies the existing checked common-mask linear optimum to a
cross-multiplied residual for a two-component normalized response. A selected
mask whose residual is zero provides an attaining endpoint; a same-mass feasible
competitor has the certified upper or lower cross-product inequality. The ratio
interpretation requires a positive threshold denominator and positive selected
and competitor response denominators. A zero residual at zero total response
does not define a ratio. Exact controls include a numerator-optimum
counterexample and retained BÖKE geometry with a synthetic second response;
they do not establish source-derived second-taxon values or a Python-to-Lean
refinement. The governed theorem uses cross-products; a direct Lean `Rat`
division equivalence is not established under the repository's axiom allowlist.

`AngularJoint` admits a supplied common allocation on a nonempty list of named
response axes, and rejects a target when a checked finite-mask optimum strictly
separates its weighted projection. The proof covers signed contrasts and any
finite declared axis list; primal acceptance checks exactly those axes. A failed
candidate allocation alone is not a proof that no allocation exists. The
marginal-box witness excludes every feasible two-sector allocation, and exact
consumer controls include retained BÖKE geometry with a synthetic complementary
response. These finite certificates do not establish source-derived joint taxa,
a complete decision procedure, or a Python-to-Lean refinement.

`AngularOptimalFace` characterizes every same-mass feasible competitor that
matches a checked finite maximum: sectors above its threshold are full, those
below are empty, and the tied sectors may share the residual mass. The proof
uses the same ordered sectors and exact integer mass scale as `AngularMask`.
If all cutoff-tied sectors have zero capacity, it also proves the selected
allocation is unique among equal-score feasible competitors. This is a
sufficient uniqueness condition; nonzero tied capacity does not by itself
prove non-uniqueness. Exact consumer controls exercise ties, zero capacities,
full mass and retained BÖKE bearings. Per-sector attainable ranges, continuous
geometry and Python-to-Lean refinement remain open.

`AngularSectorRange` gives the exact integer selection interval for one sector
within a fixed-mass group of equal-coefficient sectors: the lower endpoint is
the mass left after all other capacities are filled, and the upper endpoint is
the smaller of the sector capacity and group mass. It constructs bounded
allocations for every integer value in that interval and proves they preserve
the group score; mass exceeding total capacity is impossible. Integer masses represent finite rational choices under a
shared scale. The caller must identify the tied group and its residual mass;
this theorem does not derive that grouping from an angular-mask certificate or
establish continuous geometry or Python-to-Lean refinement.

## Formal input verification

The hosted exact-input job builds the pinned Lean toolchain's proof workspace,
independently rechecks it, audits the named statements and axioms, and runs the
selected consumer tests serially against that build. An opt-in comparison also
runs two to four isolated pytest workers against the same audited build, with two
as the default. It collects the selected population first, requires every test
to appear once, and verifies the
required checker launches and test results. It checks the build receipt and
checkout before and after the workers. Worker temporary directories and caches
are separate; no executable or receipt is transferred between jobs.

The receipt binds the checked files and toolchain within this run; it does not
authenticate external scientific sources or make the checker independent of
its compiler. The workflow is still one job and does not guarantee a short
end-to-end check. Bounded comparison worker log tails expose pytest summaries
and slow-test reports when they fit within the retained tail.
The hosted build, audit and consumer steps also log GNU time's elapsed time,
CPU time and reported maximum resident set. That memory figure is not the
combined peak of concurrent workers.

For a local serial run, use `make lean-check` in a complete checkout with the
pinned Lean toolchain. The opt-in comparison workflow runs both routes against
one audited build and checks their test and skip dispositions.
After that comparison passes, its evidence includes per-node serial and shard
JUnit durations, the shard assignment and skip disposition, bound to the
collected plan and checkout. Node identities are SHA-256 digests of collected
pytest node IDs; a matching collection is needed to identify each test. JUnit
durations include pytest setup and teardown; concurrent worker durations cannot
be summed to obtain wall time.
These measurements do not predict runtimes on other runners or authenticate
the scientific inputs.
Its `sharded_first` dispatch input reverses the execution order; use both orders
on the same revision to assess order effects. Separate hosted runs still differ
in runner conditions and are not a controlled cold-cache benchmark.
Its `worker_count` input selects the experimental process count. The evidence
records that count, `nproc`, a memory snapshot and available root cgroup limits.
Those snapshots may not describe the job's own cgroup and do not measure the
combined peak resident set of all workers.

The closed-cover checker accepts exact integer-scaled complementary covers and
strictly interior taxon-specific anchor shares. Its soundness theorem proves a
positive total response, the equivalent-cover identity, and bounds on the
cover-dependent weight for either ordering of the shares. A separate theorem
establishes uniqueness of the numerator over that response denominator when
the two anchor covers differ. The fraction consumer compares its result with the exact scaled responses before
calling the checker. Source coefficient identity, the physical interpretation
of shares, and refinement of the Python adapter remain caller obligations;
the theorem does not prove interval attainability or a continuous model.

The anchor-share checker checks conditional bounds for `B1/K` when
`B1 + B2 = K` on the supplied common integer scale, including feasible endpoint
witnesses. The native source consumer calculates the corresponding rational
box extrema exactly, and the certificate checks that its returned values match
those witnesses. The executable checks the box and endpoint witnesses, not
individual rational points. Under separately supplied feasibility and
positive-denominator premises,
Lean also proves the ordering for rational completions represented by integer
numerators and positive denominators, provided the scaled box and total
constraints hold. This uses exact cross-products and does not require rounding.
The correspondence between host rational encoding and these Lean premises is
not itself verified.
For the six retained target–taxon boxes, both bounds are tighter than the
previous conservative enclosure. In the two SOLSOE83 boxes the resulting
widths are approximately 69.5% and 63.8% of the previous widths. These are
box-conditional results, not measured improvements in integration accuracy:
source identity, input enclosures, host encoding, model applicability and
physical attainment remain premises. The enclosing coefficient boxes retain
their existing numerical integration and rounding uncertainty.

The checked source intervals can be reproduced under `artifacts/` using a
gate-owned build:

```sh
PYTHONPATH=packages/bijux-pollenomics-dev/src python -m \
  bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.anchor_share_certificate \
  --source reports/science/pollen-reconstruction/spatial-field-forward/continuous-receiver/receiver-angle-moments-result.json \
  --sha256 79aabe3fb9f63d0bfeaf899fa65682be32ac31ab872a8989ec7f2eefaf657d4f \
  --checker "$LEAN_BUILD_ROOT/.lake/build/bin/anchor-share-checker" \
  > artifacts/anchor-share-bounds.json
```

The closed-cover sharpness results use two explicit distinct rational cover
families. For every integer `n > 1`, their selected weights approach the two
ordered shares within `1/n`; the formulas retain exact positive denominators.
The midpoint bound and endpoint radius comparison apply to weight error per
unit anchor contrast. The limit argument is represented by its finite error
bounds and integer arithmetic, rather than an analytic supremum theorem.

The closed-cover executable checks the numerator and positive denominator of
each returned fraction against the exact responses. Its soundness theorem
connects those fractions to the geometric identity, and for ordered shares
bounds the returned weight by cross multiplication. A separate theorem proves
uniqueness for any candidate numerator and denominator satisfying that identity
when the two covers differ. Interpretation of a rational candidate requires a
nonzero denominator; source provenance and Python refinement remain premises.

The closed-cover rational minimax proof constructs two distinct-cover inputs
that the executable admits. For any positive rational tolerance, an explicit
family member approaches each endpoint inside that tolerance. For any rational
center and radius represented over a common positive denominator, a radius
strictly below half the share gap fails on one of the constructed inputs. With
the checked midpoint upper bound, this establishes the finite rational
minimax claim; physical share provenance and a theorem over arbitrary real
inputs remain outside its scope.

The spatial refinement checker validates the returned exact weighted endpoint
totals as well as mass conservation and child enclosure. The resulting proof
nests those totals inside the parent bound. Exact ring masses and the field
enclosures remain supplied premises; no continuous angular monotonicity or
physical geometry is established by this finite checker.

The radial-order checker proves strict normalized-parameter ordering for
nonnegative ordered integer-scaled radii and supplied exact positive roots of
the common-offset equations. The proof handles negative parameters and a zero
crossing without differentiation. It verifies the returned rational ratios and
their strict order; a signed contrast fixes the ratio gap's sign. A synthetic
anchor control compares the result with the existing angular-mean function.
Connections from given
coordinates to root certificates, irrational-root enclosures, the general
real-valued field and empirical relevance remain outside this checker.

The radial-root checker verifies adjacent scaled integer squares enclosing the
supplied positive-offset radicand. The checked theorem places every represented
nonnegative rational exact root inside that bracket. The Python consumer returns
the checked integer endpoints as exact fractions. Existence of an arbitrary
real square root and the connection from anchor geometry to the radicand remain
outside this finite checker. The radial-order checker does not yet consume these
enclosures to establish order for irrational roots.

The radial-root separation checker compares signed ratio bounds derived from
two checked same-scale square brackets and validates the returned rational
bounds. When these bounds separate, its theorem orders all represented positive
rational values inside the brackets, including approximations that are not exact
roots; overlapping bounds are inconclusive and refused. Arbitrary-real root
interpretation and the connection to anchor geometry remain outside this finite
certificate.

The radial anchor-geometry checker derives the dot product and squared offset
from integer-scaled planar coordinates, then verifies separated ratio bounds.
The proof orders all positive rational values within the checked brackets and
tracks the sign of the coordinate-derived contrast. Captured BÖKE, BUS and
SOLSOE83 coordinates are exercised after source digest verification. The
real-root interpretation, projection and field formula remain premises.

The conditional radial field bounds transform the checked ratio endpoints
into mean bounds and prove their signed enclosure for represented rational
values in the root brackets. They do not prove that a real root is represented
or establish the angular integration formula.

The pointwise planar field checker verifies exact inverse-square fractions and
their unit-interval bounds for distinct anchors. The radial radicand is also
identified with the cosine-integral discriminant. Projection, physical source
semantics, real roots and the angular integration itself remain premises.

The pointwise field checker also verifies the exact absolute rational residual
between a represented observation and the checked field fraction. Captured
centre-weight evidence uses this check without asserting a scientific error
tolerance or proving the source coordinate projection.
The typed pointwise command evaluator has separate soundness contracts for its
field and residual branches. JSON decoding and operating-system execution remain
outside those typed theorems and are exercised by executable controls.

The age-window checker can return explicit `selected` or `excluded` decisions
when the request sets `output` to `branch`; requests without it retain the
existing `accepted` response. The typed age and finite-direction evaluators
have separately audited branch contracts. These theorems do not verify JSON
decoding or operating-system execution. An `unsupported-mixed` direction
means the valid input satisfies none of the three certified direction checks;
it does not establish a physical interpretation.

The deepest-detection checker also accepts an optional batch of concrete binary
completion witnesses aligned with its returned candidate indices. The governed
branch proofs establish that each accepted witness respects the represented
cells and has the claimed first positive; decoding, execution and source-to-cell
translation remain outside these theorems. The source report uses a sparse
encoding: listed unknown sample IDs are positive and all other unknown cells
are zero. These are conditional examples, not imputed source observations.
A witnessed request returns `witnesses-accepted`; the consumer refuses the
legacy `accepted` response so an older checker cannot silently ignore witnesses.

Complete detection requests may also be checked in bounded batches. Every
member must include witnesses, resolution and predecessor indices; the batch
receipt is distinct from single-request receipts. The batch theorems carry
each member's witness, uniqueness and index-resolution guarantees, while the
source adapter refuses the entire report if any batch fails.

For a represented series with a reported positive, `DeepestResolution` proves
that the reported index is the only attainable deepest result exactly when no
unknown cell precedes it. The optional typed resolution check binds the reported
index and the unknown-prefix count to the decoded cells. It leaves source
translation, JSON decoding and process execution outside the proof.

The checked predecessor-index list also supports individual conditional
resolutions. Making an earlier unknown positive makes it the first reported
positive; earlier unresolved cells can remain attainable. Making it zero
preserves the previously reported positive and reduces the unresolved prefix by
one. Resolving an index outside that prefix leaves the count unchanged. These
proofs concern represented cells, not source observation or ecological truth.

The deepest-resolution plan checker accepts a represented set of hypothetical
zero resolutions and checks the remaining earlier-unknown count. For a series
with a reported positive, the proved result is unique exactly when every
earlier unknown is selected. Unknowns outside that prefix do not establish
uniqueness. The source adapter validates its retained inventory separately;
JSON decoding and executable identity are outside the theorem.

The same checker accepts a nonempty batch of at most 1,024 plans and rejects
the batch when any member fails. The batch theorems preserve the individual
plan and uniqueness guarantees for every member. The source adapter can bind
several plans after one retained-inventory reconstruction; source custody,
JSON decoding and executable identity remain outside the batch proof.

## SEAD source-key ranges

The SEAD range checker compares each represented payload roster with its
canonical inclusive ranges and the Lean encoder. A general theorem proves that
decoding the modeled encoding returns every input list; a complementary theorem
proves canonical ranges are recovered by encoding their decoded keys. A third
theorem shows that strictly increasing positive inputs encode canonically. The
membership, expanded-length, positivity and uniqueness theorems apply to the supplied
integers; Python binds table and payload identities, checks hashes, decodes JSON
and encodes the ranges. Digest authority and checker
identity remain caller assumptions. The checker does not prove the general
Python codec round trip or the external accuracy of the captured source.

## SEAD common site support

`SeadCommonSupport` proves that the represented pairwise interval construction
contains exactly the labels supported by both inputs, and that its iteration over
a nonempty roster contains exactly the labels supported by every family. The
checker compares each emitted pairwise or intermediate common intersection with
that construction. The site reader binds the supplied phases to retained source
identities and refuses a mismatched result. The proofs do not establish source
authenticity, Python refinement, checker identity, or simultaneous occupation.

## Exact finite-direction rescaling

`FiniteDirectionScaling` proves the integer transport used when both value
columns share a positive scale and all weights share a second positive scale.
Each cross product gains the square of the value scale, and the weighted sum
gains that square times the weight scale. These positive factors preserve the
increasing, decreasing and equal conclusions accepted by the existing finite
direction checker. The executable controls also exercise unsupported mixed
signs and refuse zero weights. This is an integer rescaling result; it does not
prove Python `Fraction` construction, binary64 decoding, source semantics, or
an empirical productivity model.

## Checkout transport comparison

The manual `Formal checkout transport comparison` workflow measures a full
checkout against a sparse checkout restored from a same-run Git object pack.
The pack receipt binds the expected commit, run, attempt and pack digest; restoration
checks object completeness, Git integrity and the tracked checkout before
comparing its tree and index with an independent full checkout. The receipt is
not a signature and the experiment trusts GitHub's checkout and artifact service.
It does not replace the production exact-input workflow or establish consumer
parity or a hosted speedup. Compare checkout, transfer, verification, queueing
and the producer-to-consumer critical path before considering a production change.

The pollen missing-completion checker certifies candidate same-sample witnesses
for supplied Boolean observations: an unreported cell may be completed either
way, while a reported zero cannot be positive. Its theorem concerns the finite
request, not source authentication, the host's count encoding, the identity of
the executable, or ecological occurrence. An optional pair-frequency request
also checks the full represented sample denominator and two complete compatible
assignments that attain its minimum and maximum joint-positive counts. Lean
bounds every compatible assignment between those endpoints. Missing cells in
these assignments are hypothetical, not observations; neither the counts nor
their ratios estimate a population frequency or a probability. Each pair is a
separate completion question and different pairs need not share one assignment.

The pollen co-detection checker also accepts explicit three-taxon queries over a
previously represented bin and verifies the complete ordered list of samples
with all three reported-positive cells. Its distinct acknowledgment prevents a
legacy checker from silently accepting the extended request. The Swedish source
account can issue a query for a named dataset and bin without enumerating all
possible triples. Pairwise witnesses need not share a sample: `(A,B)`, `(A,C)`
and `(B,C)` in three different samples are a counterexample. An empty triple
witness list concerns reported positives in represented samples; it does not
resolve missing cells or establish ecological absence. Source identity, host
encoding, the JSON/runtime bridge and executable custody remain separate.

## Shared HYDE scenario frontier

The shared-frontier checker exhaustively checks seven-step scenario histories
with a bounded number of switches, and verifies both the complete nondominated
country decline-count vectors and a feasible history for each vector. The
source consumer binds the retained country totals, country/ISO roster, years,
scenario order and exact integer encoding to a content digest. The account
counts strict declines, not area lost; the retained source-derived frontier is
computed locally rather than published here.

The result concerns the recorded country totals and a hypothetical shared
scenario history. It does not authenticate raster masks, source truth, Python
encoding, JSON/OS behavior or the supplied executable, and it gives no scenario
probabilities. The source rights declarations conflict and redistribution
review remains pending; the checker receipt does not resolve those rights.

## Declared categorical pollen effort

An optional model assumes independent categorical draws with replacement,
independent samples, and the same declared draw count in every sample. Exact
rational inputs describe the two category weights and a remaining category;
they are caller assumptions rather than estimates from native observations.
The model distinguishes joint detection within a sample, at least one such
sample, and pooled-only detection across samples. A synthetic exhaustive
sample-space test checks the formula derivation. Lean checks the represented
integer formulas and proves their detection covariance is nonpositive for
admitted weights. This sign can arise from categorical competition without
establishing ecological antagonism.

The source consumer keeps this hypothetical model separate from its native
sample witnesses and missing-cell completions, requiring the declared model
sample count to match the selected represented roster. That match does not
establish equal effort, independence or the categorical law. The checker
reports an unsupported resource profile above total 1000, 600 draws, 128
samples, or 1200 draw-sample products. Host encoding, probability-law
construction, executable custody and ecological validity remain separate.

## Fixed-site cover identity

The fixed-cover identity checker compares encoded owner, window, sample roster,
counts, homogeneous factors and PPE across represented training entries. It
verifies that entries with identical encoded inputs have identical encoded
covers. The capture comparison can request this check only when the caller
declares the deterministic fixed-site input contract; distinct inputs and
fold-specific models are not conflated.

The proof concerns structural equality of supplied rational representations.
The host normalizes its rational values before encoding; the theorem does not
prove that host conversion, source identity, model determinism, executable
custody or physical cover is correct. A caller must establish packet rights
and the claimed fixed-site model independently.

## LandClim support sign reversals

The support-sign checker verifies an exact telescoping identity and the
strict sign-reversal condition for four supplied means encoded with one
positive denominator. A reversal occurs when the matched change has one
strict sign and the combined support contribution exceeds it in the opposite
direction. Zero changes are not reversals. The checker refuses an empty batch;
it reads JSON before checking and is intended for trusted local inputs.

The source test builds rational means from keyed retained cells and their
represented binary64 areas, checks the host decomposition and submits only
comparisons with a nonempty shared support. Empty intersections remain
unavailable. Python supplies cell identities, weight construction and the
encoding, and the checker does not authenticate them. The area values are
represented computations, not enclosures of spherical geometry. The result
is a comparison of modeled supports, not evidence of land conversion or a
causal effect.

The spherical-model route also submits inclusive bounds for net and matched
changes on a positive rational scale. Its strict-reversal verdict requires
opposite signs throughout both intervals. The no-reversal verdict rules out
strict opposition for every pair in those intervals. The remaining verdict
retains unresolved signs. The theorem checks the verdicts for represented
points in the encoded bounds. The source-owned replay separately checks grid
identity, exact coordinate tokens and the analytic area enclosure.

## Rootsi holdout support in LandClim II

For a nonempty listed grid roster, every nonempty subset intersects the held
candidate set exactly when every listed sequence is held. The checker proves
a lower bound by summing eligible windows in those grids. The supplied
singleton for each other grid shows the bound is attained when reuse is
unconstrained. The proof concerns a conditional support model.

The producer reconciles the 79 held metadata candidates against all 223
Nordic sequence records and the Swedish-center modeled grid windows. In the
current sources, 20 of 26 grids force exposure in 422 of 567 eligible windows.
The other 145 eligible windows have a surviving singleton countermodel.
Grid 1434 retains the Norwegian alternative `937075:bjornfjell`. The sole
listed sequence for grid 1436 is Finnish `937075:MUKK`. The source replay
rejects a country-filtered roster. It reports 82 no-data windows and one
invalid window outside the eligible denominator.

Generate and verify the exact account from the repository root with the locked
Python environment and a locally built `rootsi-landclim-support-checker`.

```sh
python -m bijux_pollenomics_dev.source_completion.rootsi_landclim_support.delivery \
  --repository . --checker "$checker" --checker-sha256 "$checker_sha256" \
  --output artifacts/rootsi-landclim-support-certificate
python -m bijux_pollenomics_dev.source_completion.rootsi_landclim_support.delivery \
  --repository . --checker "$checker" --checker-sha256 "$checker_sha256" \
  --verify artifacts/rootsi-landclim-support-certificate \
  --manifest-sha256 "$trusted_manifest_sha256"
```

The reader repeats the source reconciliation and checks all published bytes
against the trusted manifest. The checker verifies the represented finite
population. The publisher binds that population to source identities and keeps
unavailable outcomes visible. Actual contributor windows, file reuse,
sequence rights and empirical independence remain unresolved.

## Bökesjön sampled-age comparison

The Bökesjön point consumer checks the represented site, dataset, collection,
chronology and sample identities before submitting its point-age decisions.
The sampled-order consumer compares adjacent represented points only. One
complete owner has a vacuous nondecreasing order with zero comparisons; the
reader records `vacuous_no_comparisons` and does not claim a checker launch.
Typed source and account comparisons detect changes observed during checking,
but do not create an atomic snapshot or exclude change-and-restore. These
checks do not establish an age-depth model, interval membership probability,
or the outstanding KRAG source reconciliation.

## Signed LOVE panel closure

The signed-panel checker admits a nonempty, uniquely named ordered roster,
positive shared denominators, the complete supplied local-weight and correction
sums, and a signed numerator for every taxon. Each row also passes the existing
scalar LOVE equation checker. The closure theorem shows that the signed
numerators sum exactly to their common denominator; individual results may be
negative. Input JSON is intended for trusted local use and is read before
validation, with no executable resource bound.

A source test captures the actual analytical consumer inputs on the three
supported C0023 example rings, aligns the taxon axis in Python, and compares
the results with one pinned trace snapshot and the exact represented equation.
The host supplies the axis and encodings; Lean does not authenticate source
identity or derive correction factors. Agreement of floating execution uses a
stated numerical tolerance, not a proved error bound. Exact signed closure does
not establish physical validity, nonnegative cover, or validity after clipping.

## Grouped LOVE conditioning

The grouped-conditioning checker compares two operations on the same supplied
signed groups: clamping each component before grouping, and grouping signed
components before clamping. Each order must have positive surviving mass and
passes the existing conditioning checker. The theorem proves equality of the
group numerators and their positive denominators when each group contains only
nonnegative or only nonpositive components. This is sufficient, not a claim
that every agreeing grouping has that property. Mixed signs can produce
different normalized outputs; neither ordering is selected as ecological
policy by this check.

The source test uses an explicitly hypothetical first-two/rest grouping on
three supported C0023 example rings, checks that the Python host maps each
named taxon exactly once, and compares with the actual conditioning consumer.
The checker receives represented values and groups, not authenticated taxon
identities or source provenance. Its input is intended for trusted local use
and is read before validation without an executable resource bound. Exact
arithmetic does not prove floating error bounds, the source geometry, or the
scientific admissibility of a grouping.

## Additive LOVE shell split

The forward-mass library proves that splitting a shell leaves each represented
mass, the total, and the normalized response unchanged when each taxon's parent
kernel is exactly the sum of its two supplied child kernels and the same
terrestrial fraction, cover, productivity, regional mass and other-shell terms
are retained. The normalized claim requires a positive total. The theorem does
not derive physical kernel additivity or authenticate axes.

The C0024 consumer test uses a hypothetical equal kernel split of a nonzero
represented shell and submits both representations to the existing forward-mass
checker. Its positive areas `(2, 1, 1)` are a synthetic premise, not measured
C0024 geometry. The test separately refuses a zero hypothetical child area and
checks a nonadditive synthetic counterexample; zero terrestrial fraction remains
a distinct valid input. Floating execution is compared within a tolerance and
is not proved correctly rounded. No physical sub-shell kernel, RSAP or ecological
interpretation follows from the arithmetic identity.

## Conditional window reassignment bound

The window-reassignment checker verifies a nonempty unique named window axis,
equal reported total mass in both assignments, and the sum of positive
old-minus-new window differences. The theorem shows that this sum lower-bounds
any departing mass satisfying the supplied per-window inequality; a second
theorem derives that inequality from a complete retained/departed/arrived mass
partition. The checker does not construct or authenticate that partition.

The Tibetanus test uses the pinned public aggregate report and its existing
source-summary checks for each of four parameter scenarios, checking total,
per-taxon and residual mass separately. This does not recover or verify the
private sample-level chronology join, identify moved samples, establish either
chronology, or prove that the supplied counts are source truth. Interpreting
the aggregate bound as actual reassigned counts depends on a complete,
unchanged-count sample assignment. Missing windows are not substituted with
zero. The checker reads JSON before validation and is intended for trusted
local inputs; no executable resource bound is claimed.

## Nordic native measure dispositions

The native measure checker verifies the first failing predicate and conservation
of observation counts for ordered batches of at most 512 represented records.
The host supplies the six predicate flags and sequential numeric identifiers;
the Python source test independently checks literal observation identifier
uniqueness across batches and reconciles the represented groups with the pinned
Nordic source-measure report. It reads the pinned cohort and relational inputs,
but does not authenticate the historical producer or establish source truth.

Counts refer to observations, not pollen grains. Samples may occur in several
strata, so distinct-sample counts cannot be added across strata. The check does
not establish LRA eligibility or the scientific interpretation of a record.
Its JSON input is read before the batch-size check and is intended for trusted
local use.

## Conditional sample counts for LandClim windows

For a caller-selected positive integer lattice, the LandClim window sample
screen represents each marked half-open window as a closed integer band. The
existing depth-order checker certifies that those bands form a separated chain;
its generated lower-end ticks are proof witnesses, not observed sample ages.
The checked chain has a minimum hitting-roster size equal to its length.

The source consumer compares this lower bound to the workbook's reported
nPollenSamples field, independently of nTWs. A smaller count conflicts with
the combined assumptions that each marked window contains a roster sample,
the reported count bounds that roster, each sample has one selected point age
on the chosen lattice, and the hypothetical half-open convention applies. A
sample with two possible ages in different windows does not satisfy this
single-valued assumption. A sufficient count is
inconclusive. Missing or malformed sample counts remain unavailable; no
membership, flag meaning, age accuracy, source authentication, or chronology
correction is inferred.

## Finite cumulative ring order

For two positive four-ring vectors, the ring-order checker verifies exact
cross-multiplied cumulative dominance. Its theorem proves that every common
nonincreasing integer weight vector preserves that order after normalization.
A common positive weight scale permits exact rational weights; separate
positive vector scales are supplied by the Python encoder. The proof concerns
represented integers, and the encoding and source identities remain host
premises.

The optional checked English receiver account applies the checker to every
pair in the single hash-verified retained report snapshot in batches of at most
128. It neither recomputes the source kernels nor bounds their numerical error.
The result concerns the represented finite rings, not continuous transport,
measured vegetation or independent physical validation. The checker reads JSON
before its batch limit, and integer size and host scaling are not resource
bounded; use trusted local inputs.

## Paired finite outcome completions

The paired-outcome checker validates an ordered list of represented win,
loss, tie and missing categories and its four counts. The theorem bounds the
number of wins in every completion preserving each defined outcome between
the observed win count and that count plus the number missing. Both endpoints
are attainable by unconstrained categorical completions; this does not show
that either completion is physically possible under a scientific model.

The paired pollen audit optionally sends the categories derived from its
existing positional score comparisons to this checker. Classification of
floating scores, the retained object identities and positional pairing are
host and source premises; equal seeds alone do not establish pairing. The
reported floating fractions are numerical divisions of the integer endpoints,
not exact rational outputs proved by Lean. The signed and conditioned profiles
remain separate finite populations, and the bounds are not superiority
probabilities. The real retained object store is an optional local input:
hosted checker coverage without it exercises synthetic data only. The checker
reads JSON before its 2,048-outcome limit and is intended for trusted local
inputs.

## Finite two-taxon count bias

For positive fixed first and second response factors `a` and `b`, the first
inverse share at pollen fraction `x` is `b*x / (a*(1-x) + b*x)`. Its exact
rational tangent remainder has the sign of `a-b`: the inverse is convex when
`a > b`, concave when `a < b`, and linear when they are equal. The
`TwoTaxonCountBias` theorems establish the corresponding nonnegative or
nonpositive expected-minus-plug-in difference for a positive number of
independent Bernoulli trials and a fixed rational probability in `[0, 1]`.
The recursive expectation derives its first moment by induction. A finite
product construction proves the existence of the common integer scale and
each exact inverse outcome for arbitrary admitted rational inputs; the final
theorems do not assume those witnesses. The proof does not assume the bias
direction or rely on floating-point curvature calculations.

The source-bound `common_cover.count_bias` consumer reads the same retained
matched-window counts and binary64 response products as the conditional
adequacy consumer. For the BUS 0–100 BP window, 52 Betula and 8 Ulmus give
`p = 52/60`; interpreting each response as its exact represented binary64
value gives an inverse at `p` of approximately `0.5658512336456041` and an
exact 61-outcome expectation of approximately `0.5765764465559652`. The
reported difference is approximately `+0.0107252129103611`. The consumer
retains exact fractions, the admitted source identities, and a common-integer-scale
witness for each inverse outcome in its output. It checks the witness equations
and the unnormalized binomial mass and first moment against the finite sum. Its
bounded arithmetic is independently checked using a binomial probability
recurrence and small Bernoulli-path enumerations.

The calculation is a conditional plug-in illustration, not an estimate of an
unknown sampling bias or a confirmation of ecological accuracy. It does not
establish independent physical observations, response-factor truth, source
correctness or a Python-to-Lean refinement. The conditional null calibration
and the joint counting-set analysis address different questions.

## AADR source-evidence conflicts

The AADR evidence checker receives bounded, already-decoded canonical claims.
It checks pairwise coordinate and chronology conflict flags; the accompanying
Lean results establish permutation invariance, show that missing complements
cannot create conflict, and show that one shared decoded value has no conflict.
The host observer reads the actual source panels through the maintained decoder
and reconciler, binds their identities to the saved report, compares source-row
references and serialized coordinate/chronology decisions, then passes exact
rational representations to the checker. The checked retained population is
1,325 source IDs; synthetic controls include both panel orders, equivalent
spellings, missing and invalid evidence, and a genuine decimal conflict.

The observer trusts the supplied checker executable. It does not prove the
Python decoder correct, authenticate original acquisition or source truth,
validate spatial geometry or arbitrary report metadata, or confer scientific,
chronology, geographic or rights admission. A claim outside the documented
bounded representation is refused, not certified.

The binary grouping checker proves finite integer uniqueness under explicit fit and strict preconditioned separation bounds. Its LandClim consumer independently binds represented rows and witnesses to the retained source archive; this is not a verified Python-to-Lean refinement, authentication of the historical transformation, or validation of ecological group semantics.

The onset-lag checker certifies exact integer endpoint differences, attainable
lag support, possible reversal and universal scenario-limit claims for supplied
brackets. The source consumer and its assumptions are described in
`docs/development/synthetic-onset-lags.md`; Python remains responsible for
source identity, sample-age reduction and request transport.

The owner-deletion checker binds a finite represented owner word to source-row
multiplicities and proves the signed closure contrast after deleting one
occurrence or an entire owner. The host and the separate equal-owner and
corrected-mass weighting assumptions are described in
`docs/development/bokesjon-owner-deletion.md`.

The spatial-separation checker verifies represented cross-fold edge bounds and
an attained upper edge. Its optimality theorem is conditional on the host's
source graph and the quota-forced distinctness of the upper pair; it does not
verify source identity, distance computation or scientific generalization.
The source-bound experiment and exact limits are described in
[`nordic-spatial-separation.md`](../docs/development/nordic-spatial-separation.md).

### Shared productivity and synthetic transport

`Pollenomics.SharedProductivity.check_sound` proves that each represented row
fits a checked positive rational upper multiplier and that every positive
rational multiplier is excluded at the checked lower tolerance; the latter may
use crossing constraints, endpoint shares or an open-domain endpoint.
`checked_upper_denominator` proves positivity of each upper normalization.
`Pollenomics.TransportObstruction` proves the finite shared-response cross
identity and its strict two-landscape error obstruction. Source identities,
Python conversion and the extension to real parameters remain host arguments;
these theorems do not establish native floating-point error or ecological truth.

The joint-age scenario checker verifies finite path witnesses and edge-census
counts over one shared represented age vector per scenario. Source eligibility,
geometry and the completeness of the caller's finite scenario roster remain
host premises; the source-bound synthetic scope is documented in
[`synthetic-joint-age-scenarios.md`](../docs/development/synthetic-joint-age-scenarios.md).

The playback-partition checker accepts a nonempty oldest-to-present chain of
closed intervals on a positive common integer scale. Its audited theorem shows
that every integer point between the declared endpoints belongs to a frame.
The governed consumer converts actual binary64 frame bounds to exact integer
ratios on a common scale, and checks complete, truncated, gapped and point
controls. The certificate does not authenticate source observations, prove
floating-point arithmetic, or establish the precision of the source dates.
