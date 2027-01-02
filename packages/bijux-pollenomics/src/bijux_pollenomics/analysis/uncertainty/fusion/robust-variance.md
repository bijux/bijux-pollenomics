# Conditional fusion under covariance uncertainty

These are synthetic common-target controls; no registry observations, shared
individuals, geographic selection or empirical source variances are qualified.
Let unbiased scalar estimates of one target have errors `E1,E2`, standard
deviations `σ1,σ2≥0`, and correlation in a nonempty closed interval
`[ρL,ρU]⊆[−1,1]` when both standard deviations are positive. For a weight
`w∈[0,1]`, the fused estimate is `w X1+(1−w) X2` and its variance is

`v(w,ρ)=w²σ1²+(1−w)²σ2²+2w(1−w)ρσ1σ2`.

The cross coefficient is nonnegative, so the worst value occurs at `ρU`.
Writing `a=σ1²+σ2²−2ρUσ1σ2≥0`, the constrained minimizer is the clipped
stationary point `(σ2²−ρUσ1σ2)/a` when `a>0`. If `a=0`, the objective is
constant and the code returns one endpoint without claiming uniqueness. This
also handles zero standard deviations: the cross covariance vanishes, so a
numerical `ρ` is a parameterization convention rather than a defined
correlation of a zero-variance variable. Negative source weights require a
separate endpoint analysis and are not admitted here.

For `(σ1,σ2)=(1,2)` and `ρ∈[−1,1/2]`, the worst objective is
`3(w−1)²+1`; the global minimum is `w=1`, with variance 1. Assuming ρ=0
instead gives weight `4/5` and variance `4/5`, but at ρ=1/2 its actual
variance is `28/25`. For equal standard deviations 1 and `ρU=1/2`, the
minimizer is `w=1/2` with variance `3/4`. At `ρ=1` and equal errors all weights
tie; at `ρ=−1` equal weights can cancel exactly. The tests use exact rational
arithmetic. Estimators for different targets or with unknown variances do not
satisfy this contract; a shared source version is not an independent replicate.

For three unbiased regional estimates of the same target, let `w≥0` and
`Σw=1`. The compact convex covariance family is the line segment between
`Σ0=diag(1,4,9)` and singular `Σ1=v vᵀ`, `v=(1,2,3)`. Both endpoints are
positive semidefinite, hence so is every convex mixture. For nonnegative
weights `wᵀΣ1w=(w1+2w2+3w3)²≥wᵀΣ0w`, so the worst covariance is Σ1 and
the unique minimum is `(1,0,0)` with variance 1: the linear form is at least
`w1+w2+w3=1`, with equality only when `w2=w3=0`. The exact implementation
checks both endpoints; linearity establishes the whole family. This same
certificate applies to geographic weights only when each regional estimator is
unbiased for the specified geographic target. Constraints `w≥0`, `Σw=1` and
`Σw=0` are infeasible; an empty covariance family has no worst-case variance.
No sampling-design unbiasedness follows from the algebra alone.

For adjacent depths, let the named temporal contrast be `θ2−θ1` and let the
observations be `Y_i=θ_i+U+ε_i`, with common preparation error `U` and
independent zero-mean `ε_i` of variance 1, independent of `U`. Across the
compact covariance family `Var(U)∈[0,3]`, the shared term cancels exactly and
`Var(Y2−Y1)=2`. Chebyshev gives a simultaneous-family coverage of at least
`1−2/49 > 0.95` for the interval `(Y2−Y1)±7`, provided the zero-mean and
finite-variance assumptions hold. Covariance alone is insufficient if an
unknown differential bias is allowed: adding a fixed bias to one observation
leaves the covariance unchanged but can shift the contrast arbitrarily. A
Gaussian interpretation or narrower confidence interval needs additional
qualified distributional assumptions.

No admitted multi-registry covariance or common-target source provenance has
been identified. The family and sampling assumptions above are not empirical
claims; compare source ownership and joint draws with #2423 and #2134. The
finite certificate does not establish ecological accuracy or independent
sampling.
The Lean finite control checks the shared-scale lower inequality for integer-
scaled nonnegative weights; the continuous simplex optimum follows from the
algebra above. It does not verify a source covariance family.
