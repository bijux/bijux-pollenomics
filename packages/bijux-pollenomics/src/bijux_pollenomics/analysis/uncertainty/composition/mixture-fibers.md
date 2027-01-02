# Conditional compositional source identifiability

These synthetic controls use two ordered pollen categories, cereal and other,
and dimensionless deposition fractions. They do not qualify a Swedish source,
a lake, a taxonomic crosswalk or a physical vegetation area. In particular,
source deposition weights and a local deposition fraction are not land-area
fractions. Source identity, response scale, sampling, temporal and spatial
support need independent evidence before a physical interpretation.

For differentiable `p(c)` with all components strictly positive and summing
to one, define `clr_i(p)=log(p_i)−(1/k)Σ_j log(p_j)`. In direction `h`,

`D clr_i(p(c))[h] = Dp_i(c)[h]/p_i(c) − (1/k)Σ_j Dp_j(c)[h]/p_j(c)`.

The derivative vanishes exactly when all relative component derivatives are
the same. Because the derivative of `Σp_i=1` is zero, this common value must
be zero; so on a strictly positive simplex the local CLR kernel is exactly
the kernel of `Dp`. It can contain a direction without global observational
identity: on `c∈[−1,1]`, `p(c)=((1+c²)/(2+c²),1/(2+c²))` is positive and
has derivative zero at `c=0`, yet `p(1)=(2/3,1/3)` differs from
`p(0)=(1/2,1/2)`. For an unnormalized deposition vector, a common positive
scale is removed by normalization; it is not a separately identifiable
compositional parameter.

For a fixed nonnegative source matrix `D` and nonnegative weights `w`, let
`p=Dw/(1ᵀDw)` where the denominator is strictly positive. Two admitted weights
have the same p exactly when `Dw` and `Dv` are positive scalar multiples.
The positive weight ray is identifiable on a declared domain precisely when
every such feasible pair is itself positively collinear. Full column rank of
D is sufficient, but is not necessary under additional feasible-set or active
boundary constraints. A zero deposition vector is refused rather than assigned
a composition. Multiplying any column of D by a positive constant and dividing
its weight by that constant preserves deposition; the numerical weight is
therefore meaningful only with the column scale fixed.

The `synthetic-two-source` example with `D=[[1,1],[1,1]]` maps positive,
non-collinear weights `(1,2)` and `(2,1)` to `(1/2,1/2)`. With the identity
matrix those same weights give `(1/3,2/3)` and `(2/3,1/3)`; normalized weights
then determine the source ray. Scaling the first identity column by 2 and its
weight by 1/2 reproduces the original response. Exact rational tests check
all three cases and refuse zero deposition and misaligned axes.

For a separate two-source, two-taxon unnormalized block model, fix source
weights `1/2,1/2` and source cereal shares `l,b∈[0,1]`; the other taxon is
`1−l` or `1−b`. At observed cereal share `d=1/2`, both `(l,b)=(0,1)` and
`(1,0)` are feasible, as is `(1/2,1/2)`. The background cereal functional b
therefore ranges over `[0,1]`, even though the source weights are known. A
constraint `l=1/2` makes b exactly `1/2`. In general a named linear contrast
is identified exactly when it is constant on the *actual feasible fiber*;
a rank or tangent-space argument alone is insufficient at active boundaries.
At a relative-interior feasible point of a convex polyhedral fiber, checking
that the functional annihilates the null directions in the fiber's affine
hull gives the corresponding local criterion. It must not be applied outside
that interior or substituted for feasibility.

For `d=αl+(1−α)b`, `α,l,b∈[0,1]`, the executable certificate enumerates an
explicit retained finite family of joint triples, returns the exact range of
α and whether every feasible α is at least the declared threshold, and
returns unresolved `None` if no triple fits. With `l=1,b=0,d=1/2`, the
fraction is exactly `1/2`; with `l=b=1/2`, both `α=0` and `α=1` reproduce the
same observation, so the threshold `α≥1/2` is not universal. These are sharp
only over the stated finite family, not over an unenumerated continuum. The
same joint fiber bounds b and retains its attaining alternatives. See #2606
and #2613 for complementary metric and source-support questions.
