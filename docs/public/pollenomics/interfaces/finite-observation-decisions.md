---
title: Finite pollen observation and decision controls
audience: reader
type: guide
status: canonical
owner: bijux-pollenomics-docs
last_reviewed: 2027-01-01
---

# Finite pollen observation and decision controls

These examples use synthetic probabilities, not Swedish samples. Their conclusions
are conditional on the specified observation laws, state spaces, priors and losses.
Neither information ordering nor an observed zero establishes ecological absence,
physical suitability, cultivation or source accuracy.

## Parameter-independent grouping

For finite parameter states θ, fine observations X and coarse observations Y,
let K(y|x) be one stochastic channel independent of θ. A coarse decision rule
δ(a|y) induces the fine rule ∑ᵧ K(y|x)δ(a|y). Therefore every coarse rule has
exactly the same risk as an available fine rule. The minimum Bayes risk with X
cannot exceed that with Y for any proper prior and bounded loss; randomized rules
are included. Equality holds for a given prior and loss if an optimal fine rule
can be represented by such a composed coarse rule. In finite spaces an optimal
deterministic rule exists because each observation's risk is linear in the
randomized action probabilities.

The exact synthetic test groups the first two of three observed taxa. Its fine
rows are `(1/2, 1/2, 0)` and `(0, 1/2, 1/2)`; the common grouping channel
produces `(1, 0)` and `(1/2, 1/2)`. Equal prior and 0–1 loss give risk 1/4 for
both experiments. The code validates every channel row and checks all
deterministic rules independently; enumeration refuses more than 100,000 rules
rather than materializing an incomplete certificate. A state-dependent channel is not admitted as
one common garbling: it could create information about the state. A separate
four-state example observes either the first or the second bit; each experiment
has lower risk for its own bit, so neither dominates for every decision. Real
taxon merging requires authenticated concepts and a common observation process.

## Fixed decision risk under count-law misspecification

The declared neighborhood here constrains the **data-generating count law at a
fixed truth**, not a posterior or an unspecified joint model. Let a fixed rule
have losses in `[0, L]`. For distributions P and Q on the same finite count
axis, `|E_Q loss − E_P loss| ≤ L TV(P,Q)`, where `TV` is half the L1 difference.
This follows by separating positive and negative probability differences; it
does not justify applying a posterior bound to a misspecified likelihood.

For a fitted binomial `n=2, p=1/2`, the count law is `(1/4, 1/2, 1/4)`.
With equal prior on `p=1/2` and `p=3/4`, and unit misclassification loss,
the Bayes rule selects `p=3/4` only for count two. At truth `p=1/2` its
fixed-rule risk is `1/4`. Synthetic alternatives `(3/8, 1/4, 3/8)` and `(1/2, 0, 1/2)`
have total variation `1/4` and `1/2` respectively. At radius `1/4` the first
is admitted with risk `3/8`; the second is excluded. Exhaustive enumeration of
this declared finite family gives `3/8`, and the general bound gives `1/2`.
The radius is illustrative, not estimated from independent pollen replicates.
A prior may define how the fixed rule was selected, but this calculation is a
fixed-truth frequentist risk, not its posterior expected loss. Source count laws,
replication, model choice and a scientifically justified uncertainty class remain
unqualified.

## Posterior predictive tails are diagnostics

For a finite prior π, likelihood `P(x|θ)` and discrepancy `T(x,θ)`, the
inclusive posterior predictive tail is `Σθ π(θ|x) Σy P(y|θ) 1[T(y,θ) ≥ T(x,θ)]`.
The posterior denominator must be positive. Ties are included; this convention
is part of the result.

In a synthetic one-count experiment, θ is `1/4` or `3/4` with equal prior,
`X|θ` is Bernoulli and `T(x,θ)=x`. An observed zero gives tail 1; an observed
one gives tail `5/8`. Under the prior predictive null each outcome has probability
`1/2`, so the entire tail-area distribution puts mass `1/2` on each of `1`
and `5/8`, rather than being uniform. A point prior at θ=`1/2` gives an
inclusive upper tail `1/2` for one; a fair independent randomized test at
level `1/2` has exactly that rejection probability. Discreteness and tie
handling matter even without data reuse. This finite control does not establish
universal conservativeness or validate a biological model. A source-qualified
pollen model, its fitted nuisance parameters and discrepancy are still needed.

## Missing records and observed zeros

The finite MCAR model has latent presence `Z ~ Bernoulli(π)`, inclusion
`R ~ Bernoulli(r)` independent of Z and detection `Y|Z,R=1 ~ Bernoulli(d Z)`
with no false positives. The observed likelihood contributions for missing,
observed zero and observed positive are respectively `1-r`, `r(1-πd)` and
`rπd`. Their categories do not imply a missing source, an unavailable record,
a restricted record and an unreported taxon are interchangeable: those source
statuses remain distinct and their missingness mechanisms need independent
qualification. If `r=0` or `d=0`, prevalence is not identified.

A synthetic four-record ledger has two unavailable and two examined records,
one detected: the observed detection fraction is `1/2`. Coding the two missing
records as observed zeros yields `1/4`; with perfect detection this is biased
relative to prevalence `1/2`. Under the model, the expected naive fraction is
`rπd`, equal to π only in special cases such as full inclusion and detection
(or zero prevalence). The status model does not claim permission to use a
restricted source or equate zero grains with absence of vegetation or cultivation.
Source-specific Swedish coverage and a qualified inclusion mechanism are not
established by this synthetic ledger.

## Structural zeros and low intensity

For independent replicates of `X=0` with probability π and otherwise
`X ~ Poisson(λ)`, with `0≤π≤1` and `λ>0`, the zero probability is
`π+(1−π)e^(−λ)`; for `k>0`, `P(X=k)=(1−π)e^(−λ) λ^k/k!`. The likelihood
is the product of these complete count probabilities. At `π=1` λ is not
identified; as λ approaches zero the positive-state law also concentrates at
zero. The zero frequency alone identifies only the composite zero probability,
not both parameters. For `π<1` and λ>0 the complete distribution identifies
`λ=2 P(X=2)/P(X=1)`, then π from `P(X=0)`. Under independent identically
distributed replicates and fixed interior parameters, empirical probabilities
converge to those probabilities, supporting consistent estimation; shared
replicate effects or a moving boundary require separate assumptions.

A synthetic detection-only experiment takes `e^(−λ)=1/2`, comparing π=0
with π=`1/2`. Two independent replicates have positive-count distributions
`(1/4,1/2,1/4)` and `(9/16,3/8,1/16)`. The equal-prior minimum testing error
is `(1−TV)/2 = 11/32`, calculated from the complete finite laws; no test can
achieve a smaller average error for these two hypotheses. A positive detection
has nonzero probability under both, but their full distributions differ. More
independent replicates can distinguish these fixed separated laws; one observed
zero cannot. The example does not establish pollen, vegetation or cultivation
absence, nor qualify real counting effort or dependence.

## Information after deposition normalization

For strictly positive differentiable deposition `dᵢ(θ)` on a fixed taxon axis,
let `D=Σᵢdᵢ`, `pᵢ=dᵢ/D` and observe a multinomial count of fixed total N.
Differentiation gives `∇pᵢ=pᵢ(∇log dᵢ−∇log D)`. The expected information is
`I=N Σᵢ pᵢ sᵢsᵢᵀ`, where `sᵢ=∇log dᵢ−∇log D`. For N>0, a direction v
is in its nullspace exactly when every `vᵀ∇log dᵢ` is equal: the positive
weighted sum of squared centered directional scores vanishes only then. A
common multiplicative scale is therefore invisible. This is a local statement;
it does not establish global identification, source validity or interval coverage.

For synthetic `d=(1,1)`, derivative rows `(1,1)` and `(1,−1)` for scale and
contrast, and N=2, the exact information is `diag(0,2)`. An independent
calculation using `∂p=(1/2,−1/2)` gives the same contrast information. At N=0
the matrix is zero. A zero deposition component is refused because these
log-score and regularity assumptions do not apply at that boundary. Qualified
pollen counts and a source-bound response model remain necessary for application.

## Nuisance-orthogonal linear contrasts

For `y=Ac+Bη+ε`, an unbiased estimator `wᵀy` of `uᵀc` that removes η exists
exactly when the affine equations `wᵀA=uᵀ`, `wᵀB=0` are consistent. Write
these equations as `Cw=b`. For positive-definite Σ, row reduction first removes
only redundant constraints and detects contradictory ones. On the full-row-rank
basis, `w=Σ⁻¹Cᵀ(CΣ⁻¹Cᵀ)⁻¹b` minimizes `wᵀΣw`. Indeed, every feasible
perturbation h satisfies Ch=0, so `hᵀΣw=0` and its variance adds `hᵀΣh≥0`.
The exact implementation checks positive definiteness by LDLᵀ pivots and
refuses unsupported singular covariance.

For a synthetic two-observation design with identity covariance, constraints
`w₁+w₂=1` and `w₁−w₂=0` give `(1/2,1/2)` and variance `1/2` in squared
observation units. A redundant doubled first constraint is retained without
changing the result; imposing both `w₁+w₂=1` and `w₁+w₂=0` is infeasible.
These are linearized-model calculations, not a guarantee of nonlinear global
identification. A Swedish receiver model, error covariance and observation
units require independent qualification.

## A finite-universe bound on undetected taxa

Let U be a known finite taxon universe and let each actually present taxon be
detected independently in each of r independent replicates with probability at
least d. Every observed taxon must be correctly identified as present; false
positives invalidate the `U−observed` bound. The probability that any specified set of `k+1` present taxa is missed
is at most `(1−d)^(r(k+1))`. A union bound over the `choose(U,k+1)` possible
sets gives simultaneous error at most their product. Choose the smallest k
whose product is at most α, or use the trivial bound `U−observed` when no such k
exists. Thus the upper bound covers the number of unseen present taxa with
probability at least `1−α`; it does not assume all U taxa are present.

The tests enumerate every possible true richness from zero to U=4 under an
independent synthetic detection law, verifying exact error at α=1/10. Perfect
detection gives zero unseen; zero or near-zero minimum detection gives the
finite-universe trivial bound. A shared replicate failure can make simultaneous
misses positively dependent, invalidating the product probability and this
coverage argument. Without a finite universe or other restrictive assumptions,
there is no finite universal bound as detection tends to zero. The following exact sensitivity table uses U=4, zero observed taxa and α=1/10:

| Minimum detection d | r=1 | r=4 | r=8 |
| --- | ---: | ---: | ---: |
| 0 | 4 | 4 | 4 |
| 1/4 | 4 | 3 | 1 |
| 1/2 | 3 | 1 | 0 |
| 3/4 | 2 | 0 | 0 |
| 1 | 0 | 0 | 0 |

The reproducible calculation uses `unseen_upper_bound`; it concerns
sampled pollen taxa, not regional plant richness. Swedish detection protocols
and independent replicates are not established here.

## Expected information and the chosen target

Let the full state Θ consist of two independent synthetic binary variables A
and B. Candidate designs observe A, B, or a constant, all deterministically.
The proper prior specifies their success probabilities; each observation costs
one unit except the constant, which costs zero. For a deterministic readout Y,
`I(Θ;Y)=H(Y)` in bits. For probability p, binary entropy is symmetric about
`1/2` and strictly increasing on `[0,1/2]`, since its derivative is
`log₂((1−p)/p)`. Thus a finite enumeration compares exact `min(p,1−p)` values;
no numerical integration or approximate logarithm is needed.

With budget one and prior probabilities `(P(A=1),P(B=1))=(1/2,1/4)`, design A
is uniquely best for information about the full state: `I_A=1` bit and `I_B=2−(3/4)log₂3` bits. Reversing these prior
probabilities selects B; `(1/2,1/2)` ties them. The constant has zero information
and is the only feasible choice at budget zero. If the actual target is A and
A and B are independent, the B readout has zero target-specific information
even when it contains information about nuisance B. Thus the estimand matters.
The finite set has an attained optimum, and all ties are retained. These are not
qualified lake candidates, access constraints or defensible prior probabilities;
mathematical optimality grants neither field access nor scientific validity.

## Decision limits for opposite signs

Let nonempty finite families P and Q represent, respectively, strictly positive
and nonpositive change histories together with their admitted nuisance states.
Each history supplies one probability law on the same finite observation axis.
For any (possibly randomized) decision rule, the maximum of its false-positive
and false-negative probabilities over the composite families is at least its
average error for any chosen opposing pair. The latter is at least
`(1−TV(P,Q))/2`. Enumerating all opposing pairs and selecting the smallest TV
gives the strongest pairwise lower bound. In a finite family the minimum is
attained; for noncompact or nonclosed families an infimum and its attainment
must be treated separately. This bound need not be achievable simultaneously
for a composite family.

| Synthetic opposing laws | TV | Lower bound on worst error |
| --- | ---: | ---: |
| `(1/2,1/2)` and `(1/2,1/2)` | 0 | 1/2 |
| `(1,0)` and `(0,1)` | 1 | 0 |

The shared-law pair rules out a joint error tolerance below one half even if
other histories are distinguishable. A separately enumerated equal-prior
pairwise decision verifies that bound. The separated example only gives a zero
lower bound; it does not certify a composite decision procedure. Missing laws,
different observation axes and empty families are refused. These synthetic laws
are not a qualified Swedish network, chronology or sampling model.
