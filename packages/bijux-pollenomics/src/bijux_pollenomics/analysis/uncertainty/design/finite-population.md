# Conditional finite-population design and transport

This is a synthetic finite sampling design, not a probability sample of
Swedish land or an authenticated lake selection mechanism. The target frame
consists of distinct cells `i` with fixed positive area `a_i` and cover
fraction `y_i` in `[0,1]`. A declared probability law on subsets gives
inclusion indicators `I_i`, first-order probabilities `π_i=E I_i` and joint
probabilities `π_ij=E(I_i I_j)`, including `π_ii=π_i`. Empty samples may be
possible, but every target cell must have `π_i>0`. Missing or zero inclusion
probabilities do not yield an admitted estimate. The target total is
`T=Σ a_i y_i` in area units, not a count of sampled lakes.

Linearity gives `E Σ I_i a_i y_i/π_i=Σ a_i y_i`. Since the population and
sample space are finite, exchanging sums is valid. Expanding centered
indicators yields the exact design variance

`Σ_i Σ_j (π_ij−π_i π_j) a_i y_i a_j y_j/(π_i π_j)`.

The pairwise probabilities must come from one consistent design; arbitrary
pairwise numbers or an independence assumption are not substitutes. The
executable calculator obtains all inclusion probabilities from a normalized
explicit distribution on unique sample sets, and computes the expectation
and variance directly over the sample space.

The synthetic source identity `two-cell-unequal-inclusion` uses unit areas,
cover `(1,0)` and probabilities `P({a})=1/2`, `P({b})=1/4`,
`P({a,b})=1/4`. Thus `π_a=3/4`, `π_b=1/2`, `π_ab=1/4`: the total and
estimator expectation are 1 and the variance is `1/3`. With cover `(1,1)`,
the variance is `1/3+1−2/3=2/3`; the negative cross contribution depends
on `π_ab−π_aπ_b=−1/8`. The tests independently evaluate both the sampling
law and this pairwise formula. A duplicate sample, incomplete law, out-of-
frame identity, empty frame or unsupported zero inclusion is refused.

For a separate linear calibration control, two unbiased observations of a
common mean have independent variances `v1=1,v2=4`. The independently known
auxiliary total is 2, and the weights obey `w1+w2=2`, `w1,w2≥0`. Minimizing
`w1²+4w2²` gives `(w1,w2)=(8/5,2/5)` and variance `16/5`; strict positive
definiteness makes this optimum unique. Completing the square gives
`w1²+4(2−w1)² = 5(w1−8/5)²+16/5`, an exact global certificate. A negative
auxiliary total is infeasible with nonnegative weights. A singular covariance
is not covered by this unique-optimum routine: if both variances are zero,
every feasible weight pair is optimal. Matching auxiliary totals alone does
not prove uniqueness or unbiasedness of a different response model.

For transport, let `X` denote target-frame strata and `S` selection into an
archive. If `Y ⟂ S | X`, target-supported strata have `P(S=1|X)>0`, and the
stratum definitions and target proportions are qualified, iterated
expectation gives `E_target(Y)=Σ_x P_target(X=x) E(Y|X=x,S=1)`. The synthetic
two-stratum example has equal target weights and conditional means 0 and 1,
so the target mean is `1/2`. A stratum without an admitted selected mean is
refused. Positivity and exchangeability are assumptions about the selection
law, not established merely by a supplied table. In a one-stratum population
with equal numbers of zeros and ones, selecting only the ones yields selected
mean 1 and target mean `1/2`: an unmeasured selection driver can invalidate
the transport equality even when the marginal selection probability is
positive.

Actual archive-to-land inclusion probabilities, shared site identity,
auxiliary totals, selection mechanisms and geographic support remain
unqualified. A lake inclusion probability is not automatically the inclusion
probability of a land cell. See #2136 and #2143. Exact synthetic arithmetic and
a finite Lean control establish only this declared model; they do not certify
national vegetation coverage or empirical independence.
