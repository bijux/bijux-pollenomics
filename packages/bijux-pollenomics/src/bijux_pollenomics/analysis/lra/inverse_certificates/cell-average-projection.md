# Conditional cell-average source approximation

On the synthetic one-dimensional domain `[0,1]`, partition the source into
uniform cells of width `h=1/n` and let `P_h v` be the exact mean of an
`H¹(0,1)` field on each cell. An `H¹` representative is absolutely
continuous. On a cell `I` of width `h`, for every `x∈I`,

`|v(x)−mean_I(v)| ≤ h⁻¹∫_I |v(x)−v(y)|dy ≤ sqrt(h)||v'||_{L²(I)}`.

The second inequality follows from the fundamental theorem of calculus and
Cauchy–Schwarz. Integrating its square over each cell and summing gives the
valid, nonoptimal estimate `||v−P_h v||₂≤h||v'||₂`. For any specified
bounded linear forward operator `K:L²→Y` with independently justified norm
bound `||K||≤C_K`, this implies
`||Kv−KP_hv||_Y≤C_K h||v'||₂`. The constant 1 here applies to this
one-dimensional uniform partition; a two-dimensional lake geometry,
shape-regular mesh and physical kernel need their own projection constant,
operator bound and boundary assumptions.

For the checked synthetic example, `K(v)=∫₀¹ xv(x)dx` and `v(x)=x`.
Cauchy–Schwarz gives `||K||=1/sqrt(3)≤1`, while `||v'||₂=1`. The exact
response is `1/3`. Integrating the exact cell means against `x` gives
`1/3−1/(12n²)`; rational arithmetic checks the exact error and its coarser
`1/n` bound for multiple cell counts. Both integrals use the same source,
kernel, domain and units; this is a source-representation approximation,
not a comparison of different physical lake radii or a quadrature error.

A step field such as `1{x≥1/3}` is discontinuous and is not in `H¹(0,1)`;
the stated gradient-norm guarantee does not apply to it. Missing or negative
norm bounds are refused, not silently estimated. A verified bound on this
forward representation does not by itself bound local inverse cover or its
sign. The kernel, source regularity, mesh and operator constant have not been
qualified for Swedish receiver geometry; #2157 remains open.
