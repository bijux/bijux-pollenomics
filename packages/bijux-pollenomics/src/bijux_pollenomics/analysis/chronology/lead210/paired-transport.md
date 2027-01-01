# Synthetic paired-tracer transport

Consider a nonnegative mass-depth coordinate `x` and a one-dimensional,
steady advection model with constant mass accumulation `r > 0`. Each tracer
has a known positive boundary activity `S_k`, positive decay constant `λ_k`,
and the same nonnegative exchange-loss coefficient `b` per unit mass. The
linear balance `dA_k/dx = -(b + λ_k/r) A_k`, `A_k(0) = S_k`, gives
`A_k(x) = S_k exp[-x(b + λ_k/r)]`. The modeled loss is an effective one-way
exchange out of the observed compartment; it is not a general diffusion or
bioturbation model. In the synthetic table, `x` is in g/cm², `r` in
g/(cm² year), `b` in cm²/g and `λ` in year⁻¹. Boundary and measured activity
use the same arbitrary activity-per-mass unit.

For one positive mass depth per tracer and known boundary activities, the
Jacobian of the log activity ratios with respect to `(r, b)` has determinant
`x²(λ₂ - λ₁)/r²`. It is nonzero exactly when the two decay constants differ.
Here the model equations additionally give global identification within the
declared positive-rate, common-loss domain: the two log slopes determine
`1/r`, and then `b`. The rank test by itself is a local statement; it does
not establish global identification in other observation models.

| Rate `r` | Shared loss `b` | Decays | Negative log slopes |
| --- | --- | --- | --- |
| 1 | 1 | 1, 1 | 2, 2 |
| 1/2 | 0 | 1, 1 | 2, 2 |
| 1 | 1 | 1, 2 | 2, 3 |
| 1/2 | 0 | 1, 2 | 2, 4 |

The first two settings have identical profiles at every mass when the two
boundary activities match, despite different rates and losses. The final
two are separated by the second decay response. With only one tracer, the
first ambiguity also survives. If each boundary activity is unknown and only
one positive-depth measurement per tracer is available, each candidate rate
and loss can be paired with a positive boundary activity that reproduces the
measurements. If each tracer has a different exchange loss, the two slopes do
not separate the rate from those losses. Neither case qualifies common
transport merely by achieving a fitted pair of activities.

These are exact, synthetic controls, not a paired Swedish sediment record or a
claim of source access. Real use requires co-located activity profiles, units,
background subtraction, sampling support, observation uncertainty, a
documented physical transport model and evidence that both tracers share it.
