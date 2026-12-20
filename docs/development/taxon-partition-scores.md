# Pollen scores under a declared taxon partition

`score_partition` compares the maintained `score_pollen` and stable
`hellinger_distance` consumers on one named native panel and an exhaustive,
disjoint partition of that panel. Each group sums its represented predicted
fractions and observed counts; the count denominator remains the same. The
result retains the caller's native panel, partition, values and both score
objects. It does not silently reclose predictions, turn a missing count into
zero or infer that a grouping is ecologically appropriate. Missing counts and
zero total counts retain the scorer's explicit statuses and have no Hellinger
score. A positive count with zero predicted probability retains the scorer's
null deviance and impossible-support flag. Pooling may make the corresponding
group probability positive, in which case the pooled deviance can be finite.

The identities below concern exact closed probability vectors. The actual
consumers evaluate represented binary64 fractions, have their documented
closure tolerance and numerical limits, and are not proved by these real-value
identities. A bound or equality for the mathematical model is not by itself a
runtime or source-data certificate.

## Total variation and per-taxon MAE

For observed fractions `p_i`, predicted fractions `q_i`, and a group `g`, put
`P_g = sum_i p_i` and `Q_g = sum_i q_i`. The triangle inequality gives

`TV_grouped = (1/2) sum_g |P_g-Q_g| <= (1/2) sum_i |p_i-q_i| = TV_native`.

Equality holds exactly when, within every group, the nonzero signed differences
`p_i-q_i` all have the same sign. This condition follows from equality in the
real triangle inequality, including zero differences. It applies to each fixed
pair of compositions; it does not preserve a ranking across different models.
The included three-taxon control has a strict native-panel winner and the
opposite grouped winner.

On a panel of `n` taxa, the scorer's fraction-unit MAE is `2*TV/n`. After
pooling into `m` groups its denominator is `m`, so it need not contract even
though TV does. Conversely, proportionally splitting one observed/predicted
taxon into two nonnegative terms preserves its total absolute difference and
therefore TV, but increases the MAE divisor from `n` to `n+1`. The test's
integer counts permit that split without inventing fractional observations.
Scores must be compared on their declared panel and denominator.

## Squared Hellinger distance

For closed vectors, squared Hellinger distance is
`H^2 = 1 - sum_i sqrt(p_i*q_i)`. Cauchy–Schwarz gives
`sum_{i in g} sqrt(p_i*q_i) <= sqrt(P_g*Q_g)` for each group, so pooling cannot
increase `H^2`. When both group totals are positive, equality holds exactly when
`p_i/P_g = q_i/Q_g` for every member. If either group total is zero, both sides
of that group's affinity inequality are zero and equality is automatic; no
undefined conditional composition is introduced. The maintained consumer
returns Hellinger distance, so the account squares that returned value.

## Count-conditioned deviance

Let `c_i` be nonnegative integer observations, `N=sum_i c_i > 0`, and
`p_i=c_i/N`. For finite native deviance, every positive `c_i` has `q_i > 0`;
zero observed terms contribute zero. For each group with `P_g > 0`, define
`r_i=p_i/P_g` and `s_i=q_i/Q_g`. Expanding the log terms yields

`D_native - D_grouped = 2*N * sum_{g:P_g>0} P_g * KL(r_g || s_g) >= 0`.

The log-sum inequality makes each KL term nonnegative. Equality holds exactly
when these within-group compositions agree for every positive-observation group;
a group with no observed count contributes zero without imposing an equality
condition on its prediction. If a positive count has zero native probability,
the native mathematical deviance is infinite and the scorer instead returns a
null numeric value with an explicit flag. If the pooled probability remains zero,
the pooled score has the same disposition; if another group member supplies
positive probability, the pooled score can be finite. The finite subtraction
identity must not be applied to an infinity-minus-infinity case.

`retained_bokesjon_partition(repository, predicted, partition)` reuses the
existing pinned BÖKE source-account owner, binds the represented sample and
raw-evidence identities and exact source-byte hashes, and scores caller-supplied
predictions. Its example partition and predictions are hypothetical; neither
establishes an admitted taxonomic mapping, a source-correctness claim or a
model ranking for the site. The calculation does not establish redistribution
rights and publishes no new source-derived numerical result.
