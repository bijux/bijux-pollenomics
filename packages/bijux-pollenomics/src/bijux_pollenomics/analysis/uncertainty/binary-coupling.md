# Exact event bounds under binary error dependence

For finite marginal laws `μᵢ` and event cost `c(i,j)`, the minimum and maximum
of `Σᵢⱼ c(i,j)πᵢⱼ` over nonnegative tables with row sums `μ₁` and column sums
`μ₂` are transport linear programs. The independent product gives a feasible
coupling, so consistent probability marginals are feasible. The finite feasible
polytope is closed and bounded, so both extrema are attained; finite linear
programming strong duality supplies equal-valued dual optima. An explicit
primal witness and feasible dual potentials with equal objective certify sharpness;
for minimization the dual constraints are `αᵢ+βⱼ≤cᵢⱼ`, and they reverse for
maximization. Model-specific probabilities can be combined with explicit
nonnegative normalized model weights when the admissible conditional couplings
are specified for each model; no hidden independence between lakes follows.

The executable certificate specializes to two binary marginals. Writing
`p=P(X=1)`, `q=P(Y=1)` and `t=P(X=1,Y=1)`, every coupling has table
`(1-p-q+t, q-t, p-t, t)` and exactly
`max(0,p+q-1)≤t≤min(p,q)`. Every event objective is affine in `t`, so its
extrema occur at endpoints. The checker returns attaining tables and row/column
dual potentials. Tests independently check all 16 binary events and several
marginal boundary cases against dual feasibility and equal primal/dual values.
Strict `>` and nonstrict `≥` event thresholds are distinct explicit choices.

With `p=q=1/2`, the joint-positive event has bounds `[0,1/2]`: opposite and
aligned tables attain the endpoints, while the independent table gives `1/4`.
Independence or any specified covariance is an extra model assumption, not a
consequence of marginal laws. A real Swedish statement needs qualified lake
error distributions, a common regional estimand, model weights and justified
dependence; these deterministic coupling bounds alone are not coverage.

For a synthetic shared-calibration contrast `X-Y` with binary marginals,
`Var(X-Y)=Var(X)+Var(Y)-2Cov(X,Y)` and, for the table above, equals
`p+q-2t-(p-q)²`. It decreases with `t`, so the same admissible endpoint
couplings attain its variance extrema. The independent table `t=pq` gives a
separate counterfactual, not an assertion about the actual scientific law.
For `p=q=1/2`, aligned, independent and opposite couplings give variance
`0`, `1/2` and `1`, respectively. This exact control advances the shared
uncertainty question in #2134; actual PPE draws, ownership and source-qualified
covariances remain required.
