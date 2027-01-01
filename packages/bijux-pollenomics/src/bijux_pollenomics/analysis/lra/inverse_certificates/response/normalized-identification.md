# Identification in a normalized taxon response

Fix `k≥1`, strictly positive finite productivities `ρᵢ`, and the closed
simplex `cᵢ≥0`, `Σcᵢ=1`. Each response `fᵢ:[0,1]→[0,∞)` is continuous
and strictly increasing. For positive total response define
`pᵢ=ρᵢ fᵢ(cᵢ)/λ`, `λ=Σⱼρⱼfⱼ(cⱼ)>0`. An observation must itself be a
nonnegative unit-sum vector. Let `P={i:pᵢ>0}`. If `pᵢ=0`, feasibility
requires `fᵢ(0)=0` and then strict increase forces `cᵢ=0`. This treats zero
probabilities explicitly; if `fᵢ(0)>0`, such an observation is impossible.

For each positive component the normalizer must satisfy
`ρᵢ fᵢ(0)/pᵢ ≤ λ ≤ ρᵢ fᵢ(1)/pᵢ`. Intersect these intervals with `λ>0`.
The observation is feasible exactly when a normalizer in that admissible
intersection solves

`Σᵢ∈P fᵢ⁻¹(λ pᵢ/ρᵢ)=1`.

The inverse exists on each stated attainable response range. The sum is
continuous and strictly increasing in `λ` on its domain: `P` is nonempty and
all its inverse terms increase strictly. Therefore there is at most one
normalizer and cover. Existence is not automatic; the intersection can be
empty or the value 1 can be outside the attainable sum range. When the
intersection has positive endpoints `[L,U]`, the endpoint test is
`S(L)≤1≤S(U)`; if the lower endpoint zero is excluded, the analogous strict
lower-bound condition applies. Boundary covers are included by the closed
intervals and the zero-response convention. This global identification is
conditional on these fixed responses and productivities; it says nothing
about their empirical qualification or inverse conditioning.

For two taxa with `ρ=(1,1)` and `fᵢ(c)=c²`, cover `(1/4,3/4)` gives
probability `(1/10,9/10)`, while `(3/4,1/4)` gives `(9/10,1/10)`.
The shared-normalizer condition identifies the full simplex including
`(0,1)`. As a contrasting noninjective response use `f(c)=c(1−c)` for
both taxa. Every interior pair `(c,1−c)` gives `(1/2,1/2)`, including the
distinct `c=1/4` and `c=3/4`. At `c=0` or `1` the total response is zero
and this particular probability model is undefined, not a zero-probability
observation. In the separately checked affine family `fᵢ(c)=c+bᵢ`, a
positive first response floor `b₁=1/4` makes `p=(0,1)` infeasible, while
zero floors admit the boundary cover `(0,1)`. Exact executable controls
check these cases and refuse zero productivity.

The maintained `bijux_pollenomics_lra.reconstruction.regional.reveals_cover`
implements the linear inverse `cᵢ ∝ pᵢ/(PPEᵢ·depositionᵢ)`, with positive
PPE and deposition and an optional percentage-rounding step. Its unrounded
algebra is the special normalized case `fᵢ(c)=c`, `ρᵢ=PPEᵢ·depositionᵢ`.
The squared and folded responses above are synthetic and are not the
maintained REVEALS model. Data-dependent calibration, rounded percentage
outputs, model mismatch and source-qualified response domains require their
own evidence; see #2613 and #2720.

## Strong monotonicity is sufficient, not necessary

Let `F` be continuously differentiable on an open set containing a convex
parameter domain, with matching Euclidean input/output dimensions. If the
symmetric Jacobian part satisfies `(J+Jᵀ)/2 ≽ μI` uniformly for `μ>0`,
integrating along the line segment gives
`(F(x)−F(y))·(x−y)≥μ||x−y||²`. Cauchy–Schwarz then implies injectivity and
`||x−y||≤||F(x)−F(y)||/μ`. The property is sufficient, not necessary.

For the exact linear control `F(x)=Mx`,
`M=[[2,1],[1,2]]`, `dᵀMd=||d||²+(d₁+d₂)²≥||d||²`; `μ=1` works
uniformly on `R²`. For the normalized map `N(x)=x/(x₁+x₂)` on the positive
orthant, `N(tx)=N(x)` for all `t>0`. At `(1,1)` its Jacobian has zero action
on `(1,1)`, so no strictly positive uniform symmetric lower bound exists on
that domain. Normalization and its scale direction alone do not prove that a
separately constrained simplex inverse is unstable or nonunique.
