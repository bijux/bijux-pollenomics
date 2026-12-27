# What the analytical LOVE ring example tells us

We replayed the bundled ten-taxon LOVE example with its recorded local and
regional pollen, parameters and first ten ring boundaries. The
[producer](replay.py) used the source-compatible analytical method and two
identical deterministic draws. Original DISQOVER 0.9.14 R
[case C0023](../../../docs/report/method-certification/original-r-reference/README.md)
checks the same full wrapper output under its declared numerical tolerance.

We kept the [exact report](report.json) and [100-cell ring table](ring-cover.csv)
beside this account. Only three of the first ten rings satisfy the source's
strict local-basin boundary. Their mean-radius coordinates are 9, 12.65 and
17.75 in the example's native units. Across those 30 valid taxon/ring cells,
16 estimates are negative and six exceed one. The range is -7.6443 to
8.4990; the largest within-taxon change across valid rings is 6.2606.
Invalid rings remain missing. We retained the raw analytical estimates
because clipping or closing them would conceal the method's behavior.

We conclude that this example is sensitive to ring choice and produces an
inadmissible vegetation composition. It does not validate vegetation against
an observed landscape, establish a historical basin geometry or recommend
an RSAP radius.

At the time of the retained capture, the producer was independently rerun
into an absent output directory and both numeric products matched byte for byte.
The retained code hashes do not identify the current source tree.
The report pins the three packaged example inputs and the analytical, input
and dispersal code hashes. To rerun it from the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  .venv/bin/python reports/science/analytical-love-ring-sensitivity/replay.py \
  --repository . --output artifacts/jobs/analytical-love-ring-sensitivity/reproduction
```

Use a new absent output directory for each run. The producer checks invalid
ring masking, finite valid-ring outputs and identical deterministic draws
before writing the table.


## Current executed-source report

The issued `report.json` and `ring-cover.csv` above retain their historical
identities. A current run writes a separate `analytical-love-executed-report.v1`
report, CSV and `manifest.json`; it does not replace or recertify that capture.
The [maintained producer](../../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/love/analytical_report/publication.py)
passes the exact captured example JSON buffers to the existing decoder and
unchanged analytical solver. It records the installed engine/resource bytes,
the report and publication helper owners, and reported runtime versions.

With the developer and LRA packages installed, this module also runs from an
ordinary directory outside the checkout, using the installed package resources:

```sh
python -m bijux_pollenomics_dev.source_completion.love.analytical_report \
  --output /existing/owned/artifacts/analytical-love-diagnostic
```

Supply an existing ordinary parent and a new absent output directory. For an
editable repository run, add `--repository .`; the declared engine directory
must be the actual imported engine origin. A different or stale imported root
refuses before output publication. Installed mode has no repository fallback;
missing developer tooling or packaged resources is an error.

The producer rechecks source bytes and required direct callable ownership
before attaching a complete output with exclusive, atomic publication.
Interrupted staging remains diagnostic evidence, never a current accepted
report. Existing destinations are preserved. There is no warm-cache authority;
repeat executions recompute and recheck all inputs. The
[pinned reader](../../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/love/analytical_report/reading.py)
requires the manifest SHA-256 returned by the producer, authenticates all peers
and recomputes the represented table summaries. Keep that pin separately from
the output when using it as a later byte-identity check.

The boundary includes the installed LRA package, the owned report producer and
loaded filesystem/publication helpers. Unrelated host tooling is excluded.
Direct aliases are checked against their canonical owners, and source-defined
owned Python functions have an in-process code canary. This does not authenticate
arbitrary interpreter state, generated dataclass methods, native libraries or
all transitive Python imports. Reported runtime versions are not native-library
attestation. These controls bind a diagnostic to consumed inputs; they establish
no empirical vegetation accuracy, physical basin geometry, selected chronology,
new R execution, independent human approval or valid cover composition.


## Conditioning distortion and a separate additive example

The [exact diagnostic](../../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/love/conditioning_distortion.py)
checks a signed vector `s` without assuming that its numerical sum is exactly
one. Let `N = sum(max(-s_i, 0))` and `P = sum(max(s_i, 0))`. If `P > 0`,
positive-clamp closure gives `c_i = max(s_i, 0)/P`, preserves ratios between
positive components, and has `L1(s,c) = N + |P-1|`. When `sum(s)=1` exactly,
`P=1+N`, so the distance is `2N`. A vector with no positive mass is refused.
This is not total variation between probability distributions: `s` can be
negative and therefore need not be a probability distribution.

The [source-bound test](../../../packages/bijux-pollenomics-dev/tests/source_completion/love/test_conditioning_distortion.py)
uses the exact binary64 values obtained by reading the SHA-pinned retained CSV,
then passes those same values through the current conditioning consumer. None
of these three represented rows sums to exactly one; the general relation above,
not the exactly closed specialization, applies. The results below are derived
from the saved signed values; they are not a historical conditioned output or
an empirical cover estimate.

| Retained ring | Negative mass | Signed-to-conditioned L1 |
| --- | ---: | ---: |
| 8 | 11.251591 | 22.503181 |
| 9 | 4.747925 | 9.495851 |
| 10 | 2.277636 | 4.555272 |

Separately, consider the deliberately simplified map `F(p)=(p+r)/(1+sum(r))`,
with nonnegative `r` and exactly closed nonnegative target `q` and candidate
`p`. Its signed inverse is `s=(1+sum(r))q-r`. For negative mass `N`, every
simplex candidate has `L1(p,s) >= 2N`: the negative coordinates contribute
at least `N`, and closure forces at least `N` additional change elsewhere.
Positive-clamp closure attains the bound, so the minimum forward L1 residual
is `2N/(1+sum(r))`. Minimizers need not be unique. The accompanying synthetic
check exercises equality, a second minimizer, worse candidates and invalid
inputs. This simplified result is not transferred to taxon-weighted physical
LOVE and does not establish a likelihood or least-squares optimum.

## Hypothetical regional-correction sensitivity

Under IEEE binary64 round-to-nearest arithmetic and Python's `math.fsum`
accuracy assumptions, the analytical consumer encloses the equation computed
from the supplied binary64 counts, PPE and regional corrections. If
the enclosure cannot certify the returned component signs, it reevaluates the
whole row with exact represented-input rational arithmetic and rounds the final
components to binary64. A nonzero exact value can still round to zero. This
fallback can change the last bits of other components in the same row; ordinary
rows with certified signs retain the existing arithmetic. The enclosure is a
numerical statement about supplied floats, not an uncertainty interval for the
source data or evidence of physically valid vegetation.

In one macOS arm64 measurement (Python 3.11.18, NumPy 2.4.6), the bundled
ten-taxon LOVE example ran 1,000 repeats over three valid rings. Across two
alternating timing sets, median public `run_love` times were 0.689–0.701 s
with the enclosure and 0.616–0.628 s with the enclosure check bypassed. The
cover summary frames were identical, and a separate instrumented run observed
no exact-fallback rows. A 31-taxon internal-call microbenchmark had medians
0.160 s versus 0.084 s for 3,000 rows. These are observations on this host,
not performance guarantees; workloads with ambiguous signs incur the additional
cost of exact rational recomputation.

For the signed analytical equation, hold its normalized local weights fixed:
`qᵢ ≥ 0` and `Σqᵢ = 1`. For regional correction `r`, the signed result is
`sᵢ = qᵢ(1 + Σrⱼ) − rᵢ`. If a supplied correction perturbation is `δ`, direct
subtraction gives `Δsᵢ = qᵢ Σδⱼ − δᵢ`. This remains a signed result; it is not
the result of clipping or conditioning a vegetation composition.

Suppose each declared limit `eᵢ ≥ 0` satisfies `|δᵢ| ≤ eᵢ`. Rearranging
the identity gives `Δsᵢ = −(1−qᵢ)δᵢ + qᵢ Σⱼ≠ᵢ δⱼ`. Since `0 ≤ qᵢ ≤ 1`,
the triangle inequality gives `|Δsᵢ| ≤ (1−qᵢ)eᵢ + qᵢ Σⱼ≠ᵢ eⱼ`. Summing
over components proves `||Δs||₁ ≤ 2 Σᵢ (1−qᵢ)eᵢ ≤ 2 Σᵢ eᵢ`. A component
whose baseline magnitude is strictly larger than its component bound cannot
change sign; equality does not establish a nonzero sign. These are sufficient
conditions for the specified perturbation box, not estimates of error.

The [regression witness](../../../packages/bijux-pollenomics-lra/tests/regression/workflows/test_love_correction_perturbations.py)
captures the actual unconditioned signed consumer's counts, PPE and correction
for the ten named taxa on each of the three admitted C0023 example rings. It
checks their axes and compares the captured corrections with the corresponding
regional cover and local and regional kernel terms. It then changes alternating
corrections by approximately ±1/1024, treats the resulting represented
binary64 differences as exact rational perturbations, and declares 1/512 per
component as a deliberately chosen scenario limit. The resulting 18/512 L1
bound is in cover-fraction units and applies only to that assumed box with
fixed local weights. The test separately compares the actual floating-point
consumer with the exact represented-input expression at an absolute `1e-10`
test tolerance; this comparison is not a certified floating-point bound.

No physical or numerical error enclosure for the actual regional corrections
is supplied by this example, so no bound on their true error or on the output's
true error is reported. The calculation does not cover changed local weights,
conditioned cover, uncertainty in the kernel, or measured vegetation. The
source-factor construction and general signed closure remain separate work.

## Original-source failure trace

A separate [source trace](source-trace.R) executed the authenticated DISQOVER
0.9.14 example under R 4.6.2, with the deterministic C0023 samplers.
The archive authorship and GPL (>= 2) source licence are recorded in the
[LRA notice](../../../packages/bijux-pollenomics-lra/NOTICE). Its
[summary](source-trace-summary.csv) and [200 mean-cell observations](source-trace-cells.csv)
are distinct from the historical Python replay. The trace checked all 420
C0023 values and missingness positions at the declared tolerance. The
[independent status reader](source_status.py) counts the first known stage:
70 cells fail LOVEr's strict inner-radius gate, 16 are finite and negative,
and 14 are finite and nonnegative. Six of the 30 finite cells exceed one.
The displayed ring mean is not the gate; equality with basin radius fails.

With local counts deliberately set to zero, the same 70 cells are masked and
the other 30 become nonfinite. This intervention identifies a normalization
failure in that controlled input, but the reader labels admitted nonfinite
cells `nonfinite_unknown`; it does not infer a cause for an unrelated run.
LOVEoptim instead tests cumulative terrestrial fraction: in this example its
first eligible ring is 7, while LOVEr's is 8. The original zero-land branch
was executed, but differential-evolution search was not. On an artificial
missing/finite pair, the source's LOVEr mean and quantiles retain the finite
value while its SD is missing; LOVEoptim's mean is missing and its quantiles
retain the finite value. These are wrapper-specific summary rules, not
estimates of ecological accuracy or a diagnosis of a private execution.

The source archive SHA-256 is
`ea496ae82807b52c9dd3d4b39b4dfa294bfac4068e20184ce56187bff70caf5c`,
the retained C0023 vector is
`b492684b7b7f0777237391b6e4d2c5639bc1a98ecf851a68f719a74307ba679f`,
and this trace producer is
`e49bd2a5826adf92d61201a48cea339547f63aa7d3adf7f00b8211cdfe555c24`.
The status reader authenticates its exact input trace before counting. To
repeat the source experiment, supply an absent output under an existing
repository artifact directory; the extracted source is retained beside it.

```sh
Rscript --vanilla reports/science/analytical-love-ring-sensitivity/source-trace.R \
  packages/bijux-pollenomics-lra/vendor/disqover_0.9.14.tar.gz \
  docs/report/method-certification/original-r-reference/reference-bundle/oracle/C0023.csv \
  artifacts/love-trace/trace.csv
```

```sh
python reports/science/analytical-love-ring-sensitivity/source_status.py \
  reports/science/analytical-love-ring-sensitivity/source-trace-cells.csv
```

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** Deterministic ten-taxon packaged LOVE ring output and invalid-composition diagnosis.

**Unsupported claim.** A physical relevant source area or measured vegetation accuracy.

**Actual verification performed.** Retained producer, R C0023 comparison and byte-matched replay are reported; index did not rerun them.

**Remaining input or review.** The 30 finite fixture cells include negative and greater-than-one outputs, so they are not valid cover compositions; the source basin boundary and example rings do not establish a physical RSAP or observed vegetation match. Numerical replay within the declared fixture is complete. Resolver: Local-basin source owner and qualified LOVE/ecology reviewer Reopen when: A real site has dated basin/ring support and independent local vegetation paired to admissible output.

**Cause category.** assumption|comparability

**Consequence.** Raw values remain diagnostics and cannot be closed into plausible vegetation without changing the method.

**Precise next acceptance route.** Bind a real dated basin/ring and regional input, obtain an admissible local-cover method and independent same-support vegetation, then rerun the ring comparison before revising reports/science/model-use.md.

**Negative or refused result.** Only 3/10 rings pass the basin mask; 16/30 finite output cells are negative and six >1; seven rings masked.

**Matched denominator.** Ten taxa × ten rings = 100 table cells; 30 finite cells on three unmasked rings, none a validated vegetation composition.

Retained evidence: [reports/science/analytical-love-ring-sensitivity/report.json](report.json), [reports/science/analytical-love-ring-sensitivity/ring-cover.csv](ring-cover.csv).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->
