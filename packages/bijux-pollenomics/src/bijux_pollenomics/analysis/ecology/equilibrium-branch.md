# A conditional no-fold equilibrium branch

Consider `g(x,u,a)=a x-u` on compact rational rectangles for state `x`,
forcing `u≥0` and slope `a∈[a₀,a₁]` with `0<a₀≤a₁`. For every parameter
pair the exact unique equilibrium is `x=u/a`; the checker requires its complete
attained range `[u₀/a₁,u₁/a₀]` to fit in the stated state domain. The graph of
this continuous function over the connected parameter rectangle is connected.
The Jacobian `∂g/∂x=a` has the verified strictly positive enclosure `[a₀,a₁]`,
so the branch is nonsingular and this scalar family has no fold. This proves
existence and full branch coverage as well as nonsingularity; pointwise
nonsingularity without those properties would not suffice.

For the synthetic state domain `[0,2]`, forcing `[0,2]` and slope `[1,2]`,
the full root enclosure is `[0,2]`, including both boundary roots. The function
`g=x²-u` has Jacobian `2x`, which includes zero and has a fold at `(0,0)`;
a zero-containing or unverified derivative bound is refused. A proposed
state domain excluding an admitted root is also refused. A caller's assertion
that a general interval enclosure is verified is not itself a proof; this
example's affine derivative and endpoint extrema are exact rational facts.

The result excludes only this specified mathematical mechanism. It does not
rule out other mechanisms of abrupt ecological change. Qualified ecological
equations, parameters and source observations are needed before applying it to
historical vegetation.
