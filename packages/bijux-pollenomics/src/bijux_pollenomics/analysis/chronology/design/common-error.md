# Chronology controls with shared error

This is a synthetic finite Gaussian observation model, not a qualified
Swedish chronology. For a scalar event time `t`, controls satisfy
`Yᵢ = t + C + Eᵢ`, with independent `C ~ N(0,c)` and
`Eᵢ ~ N(0,v)`, `v > 0`, `c ≥ 0`. Thus `E[Y]=t 1` and
`Σ=vI+c11ᵀ` is positive definite. With `H=1`, the exact conditional GLS
information is `HᵀΣ⁻¹H = n/(v+nc)` and its mean-estimator variance is
`v/n+c`. The executable rational calculation refuses `v=0`: in that case
`n>1` yields a singular covariance and this inverse is unavailable.

A separate decomposition `C=C₁+C₂` with nonnegative independent variances
`c₁,c₂` enters the covariance only through `c₁+c₂`. Exchanging those
components preserves the complete Gaussian control distribution and their
individual contributions are not identified. By contrast, for the qualified
basis family `vI+c11ᵀ` with at least two controls, `c=Σ₁₂` and
`v=Σ₁₁−Σ₁₂` identify these two modeled covariance components from the
population covariance. This is not a claim that either basis is a measured
laboratory process.

| Controls | v | c | Mean information | Mean variance |
| --- | --- | --- | --- | --- |
| 2 | 2 | 1 | 1/2 | 2 |
| 4 | 2 | 1 | 2/3 | 3/2 |

For a difference `Y₁−Y₂` the same common error cancels and the variance is
`2v=4`. The average retains `c`; more controls do not remove it. The modeled
quantities are conditional information and variance, not full posterior
uncertainty or independence of the real dates.

## Selecting a control for a contrast

For a two-age Gaussian prior with positive-semidefinite covariance `K`,
contrast `uᵀT`, and a new control `aᵀT+ε` with independent noise variance
`σ²>0`, Gaussian conditioning reduces contrast variance by
`(uᵀKa)²/(σ²+aᵀKa)`. For
`K=[[2,1],[1,2]]`, `u=(1,−1)`, `σ²=1`, and candidates
`(1,0)`, `(1,1)`, `(0,1)`, the exact reductions are `1/3`, `0`, `1/3`.
The finite search reports both tied optimum controls. The formula remains
valid for a singular prior if the observed predictive variance is positive.
If control noise is correlated with the state or with other controls, first
condition on existing evidence and use the resulting conditional covariances;
the independent-noise expression cannot be substituted unchanged.

A Gaussian prior on two unconstrained age states is not monotone by itself.
For example, independent identically distributed Gaussian ages have probability
`1/2` of either ordering, so the unconditioned model admits reversals. An
ordered physical chronology requires an independently justified model or
conditioning and generally has a different distribution and covariance.
The maintained chronology consumer, physical age unit, date covariance,
calibration and source-qualified control design have not been established
for this example. These controls do not establish the uncertainty of an
actual sediment record; coordinate #1318, #1562 and #2134.

For a control `Y` added after existing data `D`, the more general scalar
Gaussian reduction is `Cov(U,Y | D)² / Var(Y | D)` for contrast `U`, provided
`Var(Y | D)>0` and the conditional covariance is valid. It accommodates
shared errors only when those conditional quantities come from the actual
joint model. As an exact counterexample to reusing the independent-noise
formula, let `T,η` be independent standard normal variables and write
`Y=T+ε` with `ε=T+η`. Then `Var(ε)=2`, but `Cov(T,ε)=1`;
`Var(Y)=5` and `Cov(T,Y)=2`, so the correct reduction is `4/5`. Treating
`ε` as independent while retaining its marginal variance gives `1/3`.
