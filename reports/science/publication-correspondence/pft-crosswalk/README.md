# LandClim II PFT and LCT output crosswalk

## Our decision and evidence

We compared the published parameter table, the archived means and standard
errors, the paper's functional-type description and the available author
scripts. We accepted exact arithmetic relationships as properties of the
retained archive. We did not assign a biological meaning to `ISTS` or infer an
unseen archive-producing transformation from those relationships.

The [column ledger](columns.csv), [LCT group ledger](lct_groups.csv), [25-window results](windows.csv), and [input-hash report](report.json) bind this review to the exact PANGAEA 937075 parameter CSV, mean/SE archive, and repository source receipt. The producer reads all 50 archived CSV members: 25 mean and 25 standard-error files, each with 420 grid rows and the same 50-column header. Mean and SE grid IDs match within each time window.

The parameter table names 12 PFT codes across 31 taxon rows. The archived outputs place 13 PFT codes between 31 taxon columns and three LCT columns. Twelve PFT codes match the parameter table by exact code. `ISTS` is the sole output code with no parameter-table definition or taxon assignment. The [paper](https://essd.copernicus.org/articles/14/1581/2022/) says 12 PFTs and the [PANGAEA description](https://doi.org/10.1594/PANGAEA.937075) says 11. The original crosswalk did not retain those page bytes; the later [source manifest](../../../../data/landclim/review/provider-description-sources.json) binds both 2026-09-21 page captures by hash. **The 11/12/13 classification question and the meaning of `ISTS` remain unresolved.** An exact code match does not by itself authenticate a taxon-name transformation or a historical grouping version.

The [machine report](report.json) records **11 distinct nonempty definition strings** in the pinned parameter CSV's 12 codes: `TBE1` and `TBE2` both say “Shade-tolerant evergreen trees.” Counting description strings could explain the deposit's 11, but neither captured provider page identifies that counting rule. `ISTS` is populated in 7,692 of 10,500 archived mean rows and 7,691 of 10,500 standard-error rows. These are output cells, not independent pollen or vegetation observations. The archived PFT code remains unassigned until its generating transformation and source version are authenticated.

## Admitted output arithmetic

For all **10,500 mean grid/window rows**, the archived LCT values agree within the declared absolute tolerance of `1e-9` with these sums of the archived PFT columns:

| LCT | Published mean columns whose sum matches |
| --- | --- |
| ET | TBE1 + TBE2 + IBE + MTBE + TSE + MTSE |
| ST | IBS + **ISTS** + TBS + TSD |
| OL | LSE + GL + AL |

The maximum absolute residual is below `2e-13` for each LCT. The parameter table's ST block lists IBS, TBS and TSD; the output's ST mean includes the additional `ISTS` column numerically. This is an observed property of this archived output version, not an admission of `ISTS` taxonomy or of the paper's PFT count.

The [taxon arithmetic report](tbs-taxon-arithmetic/report.json) checks the more specific ST split against the same pinned parameter table and all 10,500 archived mean grid/window rows. The parameter table puts nine taxa under TBS. In the published output, `ISTS` equals `Corylus.avellana + Fraxinus + Quercus.deciduous` (maximum absolute residual `5.69e-14`), and `TBS` equals `Carpinus.betulus + Carpinus.orientalis + Castanea + Fagus.sylvatica + Tilia + Ulmus` (maximum `4.98e-14`). Their sum equals the sum of all nine corresponding taxon columns (maximum `1.02e-13`). The report records the parameter-table names and the declared output-name translations, including `Castanea sativa` to `Castanea`. This proves numerical correspondence in these means; it does not authenticate the taxon-name translation, define `ISTS` biologically, settle the 11/12/13 PFT count, or establish a standard-error summation rule.

The [author-name review](author-name-review/report.json) checks those nine
parameter-table names against the separately custody-bound 31-row author
taxon crosswalk, its 10,788-row source-name LUT and the archived output header.
Seven parameter names match author crosswalk source names and output columns
exactly. `Castanea sativa` maps to `Castanea` in the author LUT, then to the
archived `Castanea` column in the author crosswalk. `Quercus deciduous t.` has
no exact source-name row in either author file; the crosswalk instead has
`Quercus deciduous`. The author example's files are not authenticated as the
archived publication's transformation, so these eight supported author routes
remain version-bounded evidence, not a release-wide taxon admission. The
Quercus translation and publication-version linkage need source confirmation.

The [published paper, Sect. 3.2](https://essd.copernicus.org/articles/14/1581/2022/)
explicitly assigns deciduous Quercus type to TBS. In the retained PANGAEA
archive, the `Quercus.deciduous` mean instead contributes to `ISTS` and not
`TBS`, as the exact 10,500-row arithmetic above demonstrates. This is a
paper-versus-archive functional-type classification discrepancy. The author
source-name LUT has no exact `Quercus deciduous t.` row, and the paper does not
define the extra `ISTS` archive code. Neither source licenses relabeling the
archived column as TBS.

The [publisher's machine-readable Table 1](publisher-table-review.md) independently
lists all nine paper `TBS` taxa, including Corylus, Fraxinus and deciduous
Quercus, and contains no `ISTS` code. Its exact source bytes and license are
recorded there. This confirms the paper-side grouping but does not identify
the archive-producing transformation.

The [released-script lineage review](author-release-lineage.md) matches the
public author wrapper and its 31-taxon header to the custody-bound source
capsule and archived taxon column names. The archive's 13 PFT and three LCT
columns are outside that released script's output. Their producing
transformation and version remain unverified; the paper/archive Quercus
discrepancy cannot be resolved by the taxon-only wrapper.

Standard errors must be handled separately. The paper's Sect. 2.4 describes
delta-method aggregation of taxon, PFT and LCT uncertainty. A naive sum of
constituent PFT standard-error columns differs from the archived LCT standard
error in 7,588 ET rows, 7,892 ST rows, and 5,921 OL rows. The retained
archive does not provide the complete covariance or aggregation lineage needed
to replay those SEs, so this review does not pool them by the mean formula.

The [source-bound uncertainty check](uncertainty-bounds/report.json) applies
the necessary standard-deviation bounds for a sum to all 10,500 grid/window
rows in each of ET, ST, OL, ISTS and TBS. The lower bound is the largest
component SE minus the sum of all other component SEs, floored at zero; the
upper bound is the sum of component SEs. **No archived aggregate SE falls
outside either bound** at an absolute tolerance of `1e-9` percentage points.
The bounds are nondegenerate and both strict in 7,588 ET, 7,892 ST, 5,921 OL,
7,013 ISTS and 5,859 TBS rows; the [window ledger](uncertainty-bounds/windows.csv)
retains each denominator. This is consistent with some joint covariance for
each observed mean-addend group, but it neither identifies that covariance
nor reproduces the published delta-method computation. The author/archive
version and `ISTS` classification questions remain open.

## A finite-draw variance limit

For `n ≥ 1` equally weighted rational draws in `[0, 1]` with mean `μ`, write
`nμ = k + r`, with integer `k` and `0 ≤ r < 1`. Their population variance is
at most `(k + r²) / n − μ²`. For `n > 1`, the corresponding Bessel-corrected sample
variance bound is `n / (n − 1)` times this quantity. The bound is attained by
`k` ones, an interior value `r` when needed, and zeros; the all-ones case is
an endpoint. For example, three draws with mean `1/2` have maximum population
variance `1/6`, strictly below the general bounded-law cap `1/4`.

The [formal result](../../../../formal/Pollenomics/Statistics/FiniteDrawVariance.lean)
proves the integer-scaled bound and attaining constructions for a common
positive denominator. It concerns equally weighted finite draws; arbitrary
weighted laws can exceed this finite-draw bound. The source-bound Bökesjön
owner-resampling test checks it on all 27 equally weighted ordered draws, not
the ten unequally weighted multiset rows. That exact arithmetic check is not a
machine-checked refinement from the Python consumer to Lean. The PFT archive
does not establish a shared draw count or identify its reported uncertainty as
such a variance, so the bound is not applied to the archived estimates.

## Can the groups share one closed-total covariance?

We extended the local checks to ask whether **one real positive semidefinite
covariance** can satisfy the five observed sum identities and a constant
`ET + ST + OL` total. The [deposit](https://doi.pangaea.de/10.1594/PANGAEA.937075)
describes closed proportional estimates,
but the nonzero archived means sum to approximately 100 rather than 1.
We retained both literal residuals, without rescaling. The covariance test
is conditional on a common unit scale, the declared partial grouping and
the published constant-total interpretation.

The [joint result](joint-covariance/report.json) and
[negative/refused rows](joint-covariance/refusals.csv) retain every original
grid/window identity:

| Disposition | Grid/window rows |
| --- | ---: |
| Conditional exact-point covariance feasible | 2,420 |
| Conditional exact-point covariance infeasible | 5,611 |
| All 47 native means and SEs zero; not scored as a composition | 2,467 |
| Negative native mean; refused without clipping | 2 |
| Total source population | 10,500 |

All **8,031 assessed rows** pass the five local sum-SE bounds exactly.
Nevertheless, 5,611 fail the additional constant-total constraint:
`max(SE_ET, SE_ST, SE_OL)` must not exceed the sum of the other two.
Every deficit exceeds the earlier `1e-9` allowance; the smallest is about
0.00001508546 native units. We retain these deficits without using that
allowance as a rounding repair. The largest is **202.74965877492459** at window 14, grid 2356:
the literal ET/ST/OL SEs are `203.444207379733`, `0.275803406567034` and
`0.418745198241376`. These summaries cannot all be uncertainties of the
declared jointly closed estimand under that conditional model.

The two refused rows are window 4/grid 725 (`Castanea` mean
`-0.000677087305195939`) and window 12/grid 725 (`Picea` and `TBE1` means
both `-0.0117533696932253`). They are two rows, not three observations.
Matching `#N/A` coordinates occur in 150 rows: 45 all-zero, 99 infeasible
and six feasible. They remain missing geographic metadata, never zero
coordinates or geographic admission.

The exact-rational tree calculation tests 20 leaves and five measured
groups plus the declared zero-uncertainty total. **Twenty-two other taxon
uncertainties remain ungrouped.** Feasibility of this partial hierarchy
does not establish a complete 31-taxon covariance, a bounded random
composition with the reported means, actual shared draws or the historical
delta-method calculation. No rounding envelope is inferred and no source
value is changed. These findings require an explanation from the producing
transformation before the grouped SEs can be used as joint compositional
uncertainty; they do not resolve the `ISTS` or source-version questions.

A separate synthetic five-taxon counterexample sharpens this limitation. Its
second-moment numerator has diagonal 5, cycle-adjacent entries 3 and other
entries 0, with denominator 55 and equal component means of 1/5. Its centered
covariance numerator is `5 * second_moment_numerator - 11`, with denominator
275. The [finite-moment proof](../../../../formal/Pollenomics/Statistics/CompositionMoments.lean)
checks its zero row sums, a nonnegative covariance quadratic on integer
directions, and a negative pairing with a form proved copositive on nonnegative integer vectors. It also rules out
any finite nonnegative integer-weighted, integer-scaled witness matching those
moments. [Independent exact-rational factorization controls](../../../../packages/bijux-pollenomics-dev/tests/essd_reproduction/pft_covariance/test_five_taxon_moments.py)
verify that the second-moment matrix is positive definite and its centered
covariance is positive semidefinite. These are synthetic conditional statements,
not an archived LandClim observation; lifting them to arbitrary real-valued probability laws is not part
of the checked claim.

The [envelope proof](../../../../formal/Pollenomics/Statistics/CompositionMomentEnvelopes.lean)
keeps separate allowances for the moment entries. Under fixed total moment
mass and a positive numerator scale, a finite nonnegative integer-scaled
witness in a uniform entrywise box must have tolerance at least one quarter
of that scale. An exact 10-atom simplex example attains that boundary, retains
component means of 1/5 and has maximum normalized second-moment error `1/220`
from the synthetic matrix. This concerns the declared second-moment box; it is not a covariance
rounding envelope or a proof for arbitrary real-valued laws.

The [maintained consumer](../../../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/pft_covariance/archive.py)
ran at Git revision `dd3766f1699cbdf198a6f12e631ed47e7314da84` in 4.078 seconds,
checking the existing three raw input identities before and after execution.
The 282 mathematical and 33 consumer tests pass, with configured lint/types.
An independent standard-library calculation checks all 10,500 joins,
per-window populations and 8,080 diagnostics. It derives the unique three-LCT
zero-row-sum covariance and checks its principal minors directly, without
calling the new tree algorithm. That confirmation agrees exactly.

The joint-covariance replay uses the authenticated predecessor profile below.

## Reproduce

These consumers require the exact predecessor source receipt, while the current
raw-source receipt records a later source epoch. Use a separate Git worktree so
the receipt for the current checkout remains unchanged. The mapping and archive
must match the consumers' pinned hashes; the source verifier refuses any changed
input before producing output. With the repository's development environment
installed, run from the repository root:

```sh
landclim_python="$PWD/.venv/bin/python"
landclim_profile="$PWD/artifacts/worktrees/landclim-pft-source-profile"
git worktree add --detach "$landclim_profile" HEAD &&
cp "$landclim_profile/data/landclim/provenance/landclim-raw-predecessor.json" \
  "$landclim_profile/data/landclim/raw/landclim_sources.json" &&
export PYTHONPATH="$landclim_profile/packages/bijux-pollenomics-dev/src:$landclim_profile/packages/bijux-pollenomics/src:$landclim_profile/packages/bijux-pollenomics-lra/src" &&
cd "$landclim_profile"
```

The predecessor receipt is an intentionally modified tracked file in this
isolated worktree. It does not change the historical producer, authenticate
unavailable production inputs, or establish new source-use rights. Select absent
output directories for each command:

```sh
PYTHONDONTWRITEBYTECODE=1 "$landclim_python" -B \
  -m bijux_pollenomics_dev.essd_reproduction.pft_crosswalk \
  --repository . \
  --output artifacts/jobs/landclim-pft-crosswalk/replay
```

The producer refuses changed input hashes, a missing or duplicated window, mismatched mean/SE grid identities, changed table/output code sets, or a mean arithmetic disagreement beyond the declared tolerance. No private author input or historical R execution is used.

To replay the taxon arithmetic into another absent destination:

```sh
PYTHONDONTWRITEBYTECODE=1 "$landclim_python" -B \
  -m bijux_pollenomics_dev.essd_reproduction.pft_crosswalk \
  --repository . \
  --output artifacts/jobs/landclim-tbs-taxon-arithmetic/replay \
  --taxon-arithmetic
```

To reproduce the bounded author-name review, supply the separately retained
private source capsule; the producer authenticates its manifest, crosswalk and
source-name LUT bytes before comparing source names:

```sh
PYTHONDONTWRITEBYTECODE=1 "$landclim_python" -B \
  -m bijux_pollenomics_dev.essd_reproduction.pft_crosswalk \
  --repository . \
  --output artifacts/jobs/landclim-author-tbs-name-review/replay \
  --author-name-review \
  --author-source-root /path/to/private/landclim/author-reference
```

To replay the necessary archived SE bounds:

```sh
PYTHONDONTWRITEBYTECODE=1 "$landclim_python" -B \
  -m bijux_pollenomics_dev.essd_reproduction.pft_uncertainty_bounds \
  --repository . --output artifacts/jobs/landclim-pft-se-bounds-replay
```

To replay the joint-covariance consumer from the same physical checkout:

```sh
PYTHONDONTWRITEBYTECODE=1 "$landclim_python" -B \
  -m bijux_pollenomics_dev.essd_reproduction.pft_covariance.archive \
  --repository "$PWD" --output "$PWD/artifacts/jobs/landclim-pft-joint-covariance"
```

Retain any needed replay evidence before retiring this worktree. Restore only
its receipt to the checked-out version before using Git's worktree removal;
the original checkout and its current receipt were not changed.


<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** Archived LCT/PFT and ISTS/TBS mean arithmetic closes on pinned output. Exact partial-tree covariance diagnostics assess 8,031 rows: 2,420 feasible and 5,611 infeasible under a declared constant LCT total.

**Unsupported claim.** Biological ISTS classification or grouped SE production.

**Actual verification performed.** Actual maintained consumer at dd3766f16 reads all 25 mean/SE pairs and 10,500 rows in 4.078 seconds; 282 mathematical and 33 consumer checks plus configured lint/types pass. Independent standard-library exact covariance principal minors confirm every source join, per-window summary and 8,080 negative/refused diagnostics without calling the new algorithm.

**Remaining input or review.** All archived ISTS/TBS mean sums close, but the archive-producing PFT/LCT transform, deciduous Quercus assignment and grouped covariance/delta-method SE route remain unauthenticated. Resolver: Archive producer and qualified taxonomy/uncertainty reviewer Reopen when: Versioned producing transform and covariance inputs reproduce a named archived grid/window mean and SE.

**Cause category.** data|algorithm/numerical|qualified review

**Consequence.** Mean equality cannot be applied to SE columns or repair paper/archive classification difference.

**Precise next acceptance route.** Versioned producing transform and covariance inputs reproduce a named archived grid/window mean and SE. Then update reports/science/publication-correspondence.md.

**Negative or refused result.** All 8,031 assessed rows pass five local bounds; 5,611 violate the additional zero-total constraint, with worst deficit 202.74965877492459 native units. Keep 2,467 all-zero and two negative-native rows separate; no clipping, unit repair or inferred rounding.

**Matched denominator.** 10,500 archived grid/window rows; 31 taxon means, 13 PFT positions and three LCT columns; 12 parameter-table PFT codes. Conditional joint check uses a partial 20-leaf hierarchy plus five measured groups and a zero-total root; 22 other taxon uncertainties remain ungrouped. 150 rows have matched missing coordinates.

Retained evidence: [reports/science/publication-correspondence/pft-crosswalk/report.json](report.json), [reports/science/publication-correspondence/pft-crosswalk/uncertainty-bounds/report.json](uncertainty-bounds/report.json), [reports/science/publication-correspondence/pft-crosswalk/joint-covariance/report.json](joint-covariance/report.json), [reports/science/publication-correspondence/pft-crosswalk/joint-covariance/refusals.csv](joint-covariance/refusals.csv).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->
