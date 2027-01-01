# Conditional uniform stability around shifted equilibria

Consider the synthetic scalar family `x'=-λ(x-θ)` with fixed parameters
`θ` in a compact interval, `λ∈[λ₀,λ₁]` and `0<λ₀≤λ₁`, and radius `R>0`.
Each equilibrium is `x*=θ`. With translated displacement `z=x-θ`, the common
function `V(z)=z²` and common domain `|z|≤R` apply to every equilibrium. They
satisfy `V=z²`, `V'=-2λz²≤-2λ₀V`; the smooth vector field also ensures
existence and uniqueness. The domain is invariant, and
`|z(t)|≤exp(-λ₀t)|z(0)|`, giving uniform local exponential stability and
therefore asymptotic stability. The physical neighborhoods move with `θ`;
these are not a single fixed physical equilibrium. Exact rational evaluation
checks the derivative bound without numerical integration.

If the admitted rate interval contains `-1`, the model `x'=+(x-θ)` has an
unstable equilibrium, so the positive-rate certificate refuses it. A failed
candidate is not a proof of instability: `V=-z²` fails positivity even for
`x'=-z`, while the different candidate `V=z²` succeeds. A search that did
not find a common function would likewise be inconclusive. The checker only
certifies the stated scalar family and candidate, not arbitrary dynamics.
Qualified ecological equations, equilibria, parameter intervals, and source
observations are required before applying these statements to vegetation; no
historical equilibrium is asserted.
