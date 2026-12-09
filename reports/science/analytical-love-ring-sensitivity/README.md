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
