# Directional covariance on finite sectors

For annulus `r`, let its angular sectors have positive weights summing to one. Within the same joint scenario, the directional deposition contribution is `m_r E_r[v k]`, while averaging the cover and response separately gives `m_r E_r[v] E_r[k]`. Their difference is `m_r Cov_r(v,k)`. The nonnegative radial mass `m_r` contains the chosen radial integration and units; the same mass must be used for both calculations. Exact finite-sector integration uses the actual sector weights, not independent permutations of wind and vegetation.

For nonnegative radial masses, Cauchy–Schwarz gives

`|Σ_r m_r Cov_r(v,k)|² ≤ (Σ_r m_r Var_r(v)) (Σ_r m_r Var_r(k))`.

This is a finite-sector certificate conditional on the stated joint scenario. A continuous analogue requires measurable square-integrable angular fields and integrable radial-weighted variance bounds. Angular isotropy or constant cover makes the covariance zero, but either condition is sufficient rather than necessary. A nonconstant zero-covariance control and opposite sector assignments demonstrate that marginal distributions alone do not identify the joint effect.

On a uniform circle, `v(θ)=(1+cos θ)/2` and `k(θ)=1+a cos θ`, with `0<a≤1`, give `E[v] E[k]=1/2` and `E[v k]=1/2+a/4`. Reversing the directional response changes the sign. These are nonnegative synthetic fields, not a historical wind reconstruction. A normalized-pollen or inverse-cover error requires a positive total-deposition bound and a separately justified inverse-stability certificate; neither follows from this calculation.
