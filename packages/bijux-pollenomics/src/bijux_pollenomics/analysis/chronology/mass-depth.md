# Mass depth, sediment depth and joint chronology

Let physical depth `z∈[0,Z]` increase downward and dry bulk density `ρ(z)`
be measurable with `0<ρ₋≤ρ(z)≤ρ₊<∞` almost everywhere. Cumulative dry mass
per area is `m(z)=∫₀ᶻρ(s)ds`. The bounds make `m` strictly increasing and
bi-Lipschitz, with a unique Lipschitz inverse on its image. For a differentiable
age-per-mass function `A(m)` in time units per mass/area,
`dA/dz=(dA/dm)ρ(z)` almost everywhere; when positive, the physical depth
accumulation rate is `dz/dA=1/[(dA/dm)ρ(z)]`. Mass depth, volume and physical
depth are not interchangeable, and the age orientation and units must match.

For a synthetic two-layer core, each layer has unit thickness, constant density
in `[1,3]`, age per mass 1, and the shared dated endpoint fixes total mass 4.
All joint states satisfy `ρ₁+ρ₂=4`. The exact feasible first-layer density
and age at depth 1 are both `[1,3]`; attaining joint pairs are `(1,3)` and
`(3,1)`. Constant density `(2,2)` gives age 2. Using that control-consistent
constant-density approximation can displace the depth-one event age by at most
1, attained by both endpoints. A constant-density-only family has zero error.
The checker refuses zero density, incompatible total mass, an unsupported
reference density and values outside the joint family.

The envelope is sharp for this declared piecewise-constant family, not for
unknown geological histories. A real core needs qualified dry-mass and depth
units, density measurements, dated controls, sampling and chronology support.
No empirical density or age for a Swedish core is asserted here.

The joint age and density alternatives connect to #2554, and mass accumulation
measurement requirements connect to #2179. Neither problem is resolved by
this two-layer synthetic family; source qualification and uncertainty support
remain necessary.
