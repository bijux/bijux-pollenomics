# Conditional persistence of a finite landscape graph

This synthetic control uses a finite graph as a one-dimensional simplicial
complex, dimension-zero homology over a field such as `F₂`, and a lower-star
filtration: each vertex enters at its declared exact value and each edge at
the maximum of its endpoint values. At a tied filtration value vertices
enter before edges; components with equal births use the lower vertex index
as the elder. The numerical values are dimensionless standardized filtration
levels, not Swedish cover fractions, and no historical field is asserted.

Finite H0 pairs `(birth,death)` with positive lifetime form the off-diagonal
diagram; zero-lifetime pairs lie on the diagonal and are omitted. Each final
connected component contributes an essential birth with infinite death.
Bottleneck matchings use the `L∞` cost for two finite pairs, match unused
finite pairs to the diagonal at half their lifetime, and match essential
classes only to essential classes with absolute birth-time cost. For two
functions on the same finite complex, lower-star filtrations are tame. The
algebraic stability theorem therefore gives bottleneck distance at most
`||f−g||∞`; it requires both fields and the common complex to be qualified.
A diagram correspondence does not identify a geographically fixed feature.

For the five-vertex path, take `f=(0,3,7/4,2,0)` and
`g=(0,13/4,2,2,0)`. Their exact sup-norm difference is `ε=1/4`. The finite
pairs are respectively `{(0,3),(7/4,2)}` and `{(0,13/4)}`; both have one
essential class born at 0. Matching the long pairs costs `1/4`, and matching
the short pair to the diagonal costs `1/8`, so their bottleneck distance is
at most `1/4`. It is also at least `1/4`: the long pair cannot match the
diagonal within a smaller cost, and its only possible finite counterpart is
`1/4` away. Thus the bound is attained. The long feature's lifetime 3 is
strictly greater than `2ε=1/2`, so every matching within ε gives it an
off-diagonal partner. The short feature has lifetime `1/4` and disappears.
At equality, the path values `(0,1/2,0)` have a lifetime `1/2=2ε`; the
admissible perturbation `(0,1/4,1/4)` eliminates that off-diagonal pair.
Therefore equality does not guarantee survival.

For threshold topology use the inclusive sublevel set `{v:f(v)≤t}` and edges
with both endpoints present. If `t` is more than ε from every vertex value,
then every vertex is either present in all fields with sup error at most ε or
absent in all of them. Because edge admission is determined by its endpoints,
the whole subgraph and its H0 component count are fixed. Consequently possible
changes are confined to the union of closed bands `[f(v)−ε,f(v)+ε]`; this is
a sound candidate range, not a claim every threshold in it changes topology.
At `t=3/2`, the declared base field has two components, whereas the feasible
field `(0,3,3/2,2,0)` has three and is within ε. Both are checked by the
actual component consumer. Ties enter inclusively, and an empty sublevel has
zero components.

An admitted Swedish field, spatial complex, source-supported sup-error envelope,
representativeness and appropriate topology remain missing. Persistent features
under these conditions are not proof of historical land use; coordinate actual
field support with #2580 and #2579.
