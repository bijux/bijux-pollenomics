# Synthetic two-patch thresholds

Let `M=[[a,b],[c,d]]` be a nonnegative rational dispersal/recruitment matrix
on two named patches, including disconnected and one-way graphs. In discrete
time the extinction equilibrium of `zₜ₊₁=Mzₜ` is asymptotically stable when
`ρ(M)<1` and unstable when `ρ(M)>1`. Equality does not imply asymptotic decay.
The eigenvalues are `(a+d ± sqrt((a-d)²+4bc))/2`; nonnegativity ensures the
plus root is the spectral radius, including reducible cases. Comparing it to
one requires no approximate square root: with `R=2-a-d` and
`D=(a-d)²+4bc`, it is below one exactly when `R>0` and `R²>D`, and equal
exactly when `R≥0` and `R²=D`.

For continuous time `z'= (gM-eI)z`, with `g≥0` and `e>0`, the spectral
abscissa is `gρ(M)-e`; this differs from the spectral radius of the generator.
The checker compares `ρ(gM/e)` to one. The synthetic swap graph with unit
edge weights is critical in both formulations when `g=e=1`; doubling `e`
makes the continuous model stable. A disconnected diagonal graph with entries
`1/2` and `2` is unstable despite one locally stable component.

Linear instability only describes the zero equilibrium. In the bounded
one-patch nonlinear synthetic map `f(x)=2x` for `0≤x≤1/4`, `f(x)=1-2x` for
`1/4<x<1/2`, and `f(x)=0` for `1/2≤x≤1`, zero has local multiplier 2 but
an admissible initial state `3/4` reaches extinction immediately. Persistence
therefore requires further global assumptions; graph connectivity and a local
threshold alone do not prove it. Historical patch areas, dispersal, extinction
and source-qualified habitat identity are not supplied by this analysis.
