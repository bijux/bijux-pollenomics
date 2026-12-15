# Fixed-input homogeneous likelihood

`bijux_pollenomics_lra.api.fit_homogeneous_likelihood` fits a separately named
conditional point estimator. It does not replace the optimized LOVE profiles.
The caller supplies matching observed weights, positive local coefficients
`a`, and nonnegative fixed regional deposition `b`, on the same ordered taxon
support and deposition units. For homogeneous local cover across rings,
`a_i = PPE_i * sum_r(K_ri * terrestrial_fraction_r)`. Geometry and parameters
remain the caller's declared inputs.

For closed nonnegative cover `v`, the forward composition is
`p_i = (a_i*v_i + b_i) / sum_j(a_j*v_j + b_j)`. Write `B = sum(b)` and let
`Y_ji = (a_i*delta_ji + b_j)/(a_i+B)`. The simplex transformation
`lambda_i = v_i*(a_i+B) / sum_j(v_j*(a_j+B))` gives `p = Y @ lambda`.
Its inverse is the normalized vector `lambda_i/(a_i+B)`.

The mean negative log likelihood `-sum(q_i*log(p_i))`, for normalized
observed weights `q`, is convex in `lambda`. Zero observed weights need no
pseudocount. Actual integer counts give a multinomial sampling interpretation;
fractional weights define the same point objective without establishing its
sampling uncertainty. The function does not infer unmeasured taxa as zeros.

A feasible matrix inverse supplies an exact-composition candidate. Otherwise,
bounded pairwise simplex steps move mass between taxa, minimizing along each
direction. Each scalar root search allows at most 100 iterations. `max_steps`
limits the number of pairwise moves, including an explicit zero-step diagnostic.
Results retain actual steps, stop reason, observed mass, condition number,
objective and the declared gap tolerance. Result arrays are owned and read-only.

For gradient `g`, `g @ lambda - min(g)` bounds remaining objective
suboptimality in exact arithmetic. `converged` checks its floating-point value;
it is not an interval-arithmetic certificate or a vegetation-error bound.
When the requested tolerance is below eight binary64 epsilons and the computed
gap is near that threshold, the solver instead checks the represented vertices,
weights and mixture as exact rationals. This check requires exact simplex
closure, at most eight taxa and a bounded rational arithmetic budget. It rounds
the represented-input gap outward; unsupported cases and unresolved descent
directions refuse. The check does not certify the preceding vertex construction,
source assumptions or the exact ecological model.
The returned candidate remains inspectable after budget exhaustion. Callers
must check `converged` before accepting numerical completion. Invalid aggregate
mass, underflow, nonfinite diagnostics and unstable composition conversion
refuse execution. Vertices exceeding `max_condition_number` are refused;
the default is `1e12`. Raising that limit changes the numerical contract and
does not establish identifiability.

The likelihood entry points use `max_matrix_bytes`, defaulting to 64 MiB, as an
operational admission threshold for each dense float64 matrix they construct
from the taxon, draw, and background-ring axes. The threshold is inclusive and
may be changed explicitly by the caller. Oversized shapes are refused before
the corresponding matrix operation. Inputs are converted and validated before
all their dimensions are known, so this is not a limit on input conversion,
total process memory, simultaneous arrays, numerical-library workspace, or
computation time. It is not a biological limit or a precision guarantee.

This profile holds regional deposition, PPE, kernels and terrestrial fractions
fixed. It supplies no joint PPE uncertainty, lake-ring derivation, chronology
model, source-use permission or independent vegetation validation. A good
pollen fit can coexist with weakly identified vegetation, especially when
regional background dominates. Host workflows must bind source rows, counts,
taxon eligibility, physical cores, units and assumptions separately.

## Conditional shared-PPE draws

`bijux_pollenomics_lra.api.fit_shared_ppe_likelihood` applies the point
estimator repeatedly to fixed regional and local counts. Its caller supplies
aligned PPE means, standard deviations and a declared diagonal covariance,
plus regional and local deposition kernels. It refuses nonzero cross-taxon
covariance; the diagonal assumption must come from source evidence rather than
being inferred from this API. Row zero uses the nominal PPE means. Each later
row samples a complete PPE vector with the source-compatible nonnegative
normal rejection rule, then requires strictly positive entries for inversion.
The explicit seed, draw count and attempt cap determine the sequence.

The first `local_kernels` row is the homogeneous local domain. Every remaining
row contributes fixed regional background for that draw, after applying its
terrestrial fraction. Each PPE vector is shared between regional cover and
the local/background coefficients. Regional cover follows the source's
three-decimal percentage rounding; the resulting fractions may not sum
exactly to one. Every row must converge within the declared likelihood gap
and reproduce the direct forward pollen composition, or the entire call
refuses. The result separates nominal and stochastic rows so a host report
can exclude the nominal anchor from stochastic summaries.

Returned arrays are owned and read-only. Regional percentages use the maintained
R-compatible rounding function, including floating-point ties. Covariance
agreement uses a relative tolerance of `1e-12` and no absolute tolerance, so a
zero standard deviation requires exactly zero variance.

This is conditional sensitivity on caller-supplied geometry, counts, moments
and taxon alignment. It neither estimates cross-taxon field PPE covariance
nor makes a historical, ecological, held-out or source-rights admission.

The returned cover is checked by replaying it into the mixture. Positive mixture
components must remain positive, and every represented component must agree
within the relative closure tolerance; an absolute tolerance cannot hide lost
support. If ordinary inverse scaling loses or produces subnormal cover, scaled
arithmetic is tried and an exact rational fallback handles at most eight active
components. An unrepresentable positive cover or an exceeded exact-work budget
is refused. This protects the returned candidate's represented support; it does
not make the floating-point likelihood gap a general optimality certificate.
