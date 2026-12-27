# Count-fraction score targets

The retained [Swedish direct-pollen evaluation](../../../../docs/report/pollen-reconstruction/swedish-direct-pollen/REPORT.md) compares four frozen predictors on 39 site–bin targets from three physical lakes and a closed 16-label pollen subcomposition. It scores observed count fractions against predictions and averages bin scores within each site before weighting sites equally. The counts and resulting scores are development evidence; the observation law below is a stated model for understanding the loss, not an inferred law for those lakes or a replacement for the retained evaluation.

## Absolute loss and the finite median

Let a finite observation law put nonnegative weights summing to one on values `x_i`. Its expected absolute loss for a forecast `q` is `L(q) = Σ w_i |q - x_i|`. A median `m` has at least half the weight at or below `m` and at least half at or above it. For `q > m`, the terms at or below `m` each increase by `q-m`; every other term can decrease by at most `q-m`. Therefore `L(q)-L(m) ≥ (q-m)(2 P(X ≤ m)-1) ≥ 0`. The symmetric argument covers `q < m`.

The conditions are also necessary for a finite law. If less than half the mass is at or below `m`, moving a sufficiently small positive distance toward the next larger atom strictly lowers loss; the corresponding argument applies on the left. Ties can leave an interval of minimizing forecasts. These arguments apply to arbitrary finite real-valued atoms and weights. The [Lean theorem](../../../../formal/Pollenomics/Statistics/FiniteMedian.lean) independently proves both directions for a finite list on a common integer scale; repetition represents integer weights. Rational atoms and rational weights can be represented by a positive common scale and repetition, but that encoding and the arbitrary-real argument are not formalized by the theorem. The compiled checker validates the represented median inequalities; it does not prove that Python decoded a real source law correctly.

For a hypothetical binary count `C ~ Binomial(N, p)`, compare the count fraction `C/N` with a predicted fraction. With `N=1` and `p=1/5`, predicting zero has expected absolute error `1/5`, while the truthful probability `1/5` has error `8/25`. With `N=2`, the truthful prediction has error `32/125`. The exact consumer checks these values, the balanced tie and zero-total refusal. Componentwise medians need not themselves sum to one, so the simplex-constrained optimum is a separate question. None of these examples changes a recorded score or identifies the empirical sampling law.

A separately named binary Brier score has expected value `p(1-q)^2+(1-p)q^2 = p(1-p)+(q-p)^2`, uniquely minimized at `q=p`. This proper probabilistic alternative is not the frozen MAE policy. For the separately defined squared Hellinger loss to an observed count fraction, the finite-law expected loss is `1 - Σ sqrt(q_i) E[sqrt(C_i/N)]`. Cauchy–Schwarz shows its minimum over the closed simplex occurs at `q_i` proportional to `E[sqrt(C_i/N)]²`. For `N=1` and `p=(4/5,1/5)` the optimum is `(16/17,1/17)`, not `p`. This concerns expected **squared** Hellinger loss, not necessarily the retained mean of Hellinger distances.

## Literal log-score support

A multinomial log score assigns infinite loss when a positive observed count has zero predicted probability. The [source-bound result](report.json) checks the unchanged scored CSV and its cohort: nearest-site has 81 such cells in 36 of 39 targets, containing 427 grains; training mean and inverse distance each have 41 cells in 27 targets, containing 215 grains; the retained CLR candidate has none. These are counts in the represented table, not biological absences. Any smoothing changes the score and must be declared independently before comparison. No calibration, paired negative-log-likelihood uncertainty or selection correction follows without its own observation and multiplicity assumptions.

## Removing score terms under shared chronology

For the previously exposed Abborrtjärnen sample supports and four selected bins, the consumer reuses the pinned native counts, frozen predictions and the existing feasible nondecreasing-depth graph. It treats stored binary64 predictions as exact represented values and evaluates absolute errors as exact fractions. All 123,480 graph paths have positive closed counts in every bin; the calculation retains one shared path across bins and compares each competitor with nearest-site using equal bin and remaining-term weights.

All 48 single-term minima (16 removed taxa × three competitors) are strictly positive; the smallest is approximately 0.00136505. When **both** Alnus and Betula score terms are removed, an attainable shared path gives ridge minus nearest about −0.00378405; the other two candidates remain above nearest on that same path, so ridge is the winner there. Removing a term leaves the original observed fractions and predictions unchanged. Re-closing the remaining composition is a different operation and is not evaluated here.

These are conditional properties of fixed predictors and represented feasible memberships, not chronology probabilities, refitted predictions, biological taxon merges or evidence that a field ranking is wrong. The bins were selected after inspection. Equal-bin weighting is the declared objective here; a grain-weighted objective must keep its weights coupled to the same feasible chronology and is not inferred from these results.

The [result](report.json) records each minimum as a rational numerator and denominator, its graph path, input digests and the two-term witness. Digests establish correspondence to the represented bytes, not source authenticity, physical-core identity or a valid chronology model. The pollen records are from the [Neotoma Paleoecology Database](https://doi.org/10.17616/R3PD38) and its European Pollen Database constituent; the work of the investigators and data stewards is acknowledged. The [cohort](../../../../docs/report/pollen-reconstruction/swedish-direct-pollen/cohort.csv) identifies Abborrtjärnen, Thomas Giesecke ([dataset DOI](https://doi.org/10.21233/2vzb-bg61)); Bussjösjön, Joachim Regnéll ([dataset DOIs](https://doi.org/10.21233/PQFT-GY26) and [second DOI](https://doi.org/10.21233/mhqn-eq25)); and Bökesjön, Marie-José Gaillard-Lemdahl ([dataset DOIs](https://doi.org/10.21233/A5HN-WW50) and [second DOI](https://doi.org/10.21233/0msh-1a51)). [Neotoma’s data-use policy](https://www.neotomadb.org/data/data-use-and-embargo-policy) states CC BY 4.0 and specifies attribution to the database, constituent database and original investigators/publications. The separately maintained source accounts retain further primary-source details.

The marginal age intervals are from Li, Postl, Böhmer, Dolman and Herzschuh (2021), *Harmonized chronologies of a global late Quaternary pollen dataset (LegacyAge 1.0)*, [PANGAEA 933132](https://doi.org/10.1594/PANGAEA.933132), licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The graph and source decoders are not proved correct by the median theorem.

From the repository root, the consumer prints the result without altering retained inputs:

```sh
python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.count_score_targets > artifacts/pollen-count-score-targets.json
cmp artifacts/pollen-count-score-targets.json reports/science/pollen-reconstruction/count-score-targets/report.json
```


<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The finite-law and fixed-graph calculations characterize the stated count-fraction scoring targets and represented alternatives.

**Unsupported claim.** The controls do not establish a biological observation law, an independently validated prediction or a qualified chronology.

**Actual verification performed.** The retained result records source identities, exact rational minima and feasible shared-path witnesses; the finite integer-scale median claim has a Lean checker.

**Remaining input or review.** Independent observations, a qualified chronology and a justified loss and observation law remain necessary. Resolver: source and statistical reviewers. Reopen when: matched evidence and assumptions are qualified.

**Cause category.** data|model assumptions|comparability

**Consequence.** These development scores and mathematical controls cannot establish empirical accuracy or source-decoder correctness.

**Precise next acceptance route.** Declare the observation law and objective, qualify chronology and compare frozen predictions with independent matched data.

**Negative or refused result.** Positive observations with zero predicted probability have infinite literal multinomial loss; no unannounced smoothing is inferred.

**Matched denominator.** The retained evaluation has 39 site–bin targets from three lakes and a 16-label closed subcomposition; the shared-path calculation covers four selected bins.

Retained evidence: [source-bound result](report.json), [evaluation cohort](../../../../docs/report/pollen-reconstruction/swedish-direct-pollen/cohort.csv).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->
