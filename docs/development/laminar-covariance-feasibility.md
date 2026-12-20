# Conditional covariance for a laminar uncertainty forest

The maintained [length consumer](../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/pft_covariance/lengths.py)
admits a finite nonempty population of named nodes, nonnegative closed
intervals of uncertainty magnitudes, and an acyclic single-parent forest of
declared sums. A missing group is a leaf; an empty child tuple is a declared
zero sum. Siblings have disjoint ownership. The following real-vector argument
proves the full recurrence under those premises. It does not establish a
probability distribution on bounded compositions or identify historical draws.

## The norm interval

For child intervals `[l_i, u_i]`, write `U = sum_i u_i` and
`L = max(0, max_i(l_i - sum_{j != i} u_j))`; for no children use `L = U = 0`.
The attainable norm of their vector sum is exactly the closed interval `[L,U]`.
The triangle and reverse-triangle inequalities give necessity. Aligning every
child at its upper length attains `U`.

For sufficiency, the product of the closed length intervals and planar unit
circles is compact and connected. The sum-norm map is continuous, so its image
is a closed interval. If a lower bound exceeds the other upper bounds, give
that child its lower length and point the others oppositely at their upper
lengths; the resulting norm attains `L`. Otherwise `L = 0`. Start with all
upper lengths: if their largest exceeds the others' sum, reduce that largest
to the others' sum. The condition `L = 0` keeps it above its own lower bound.
The resulting lengths satisfy the polygon inequalities and have a zero sum.
For fixed lengths, those inequalities are sufficient: inductively the possible
norms after adding length `r` to an attainable interval `[a,b]` form
`[max(0,a-r,r-b), b+r]`, because triangle construction fills each range and
its connected union has these extrema. This proves the polygon claim, including
one or two sides. Thus both `L` and `U` are attained, and connectedness fills
all intervening values. Empty and zero-length cases follow directly.

The construction can be made explicit for a chosen target `t` in `[L,U]`.
Choose child lengths within their intervals satisfying `sum r_i >= t` and
`2 r_i <= t + sum r_j` for every child. The preceding argument proves this
bounded linear system is feasible. A finite exact linear-feasibility procedure
may select a vertex; rational bounds and target give rational selected lengths,
though the vector coordinates constructed below need not be rational. Starting
with resultant length `t`, work backward over the children. At each step choose
the preceding resultant length in both its already computed attainable interval
and `[|t-r_i|, t+r_i]`, then construct the corresponding planar triangle.
Their intersection is nonempty by the fixed-length interval result. A zero
resultant is handled by opposite vectors of the same length. This gives actual
vectors, not just a necessary envelope.

## Simultaneous forest witness

At a leaf, the attainable interval is its declared interval. For each parent,
compute `[L,U]` from the children's attainable intervals and intersect it with
the parent's declared interval. Empty intersection is necessary for refusal;
otherwise every magnitude in the intersection has the child construction above.
By induction through any finite arity and depth, choose an attainable root
vector, construct its child vectors and rotate each already-realizable child
subtree to the assigned vector. Rotations and reflections preserve every length
and internal sum; a zero child vector needs no orientation. Repeating this for
every root realizes all declared sums simultaneously in one plane. Distinct
roots and ungrouped leaves may have arbitrary relative orientations. The Gram
matrix of all resulting vectors is real positive semidefinite and has the
specified norms and sums. Conversely, every PSD covariance has a Gram
representation whose norms obey the same inequalities, proving necessity.

An empty group has norm zero, and a leaf with length zero has the zero vector.
A parent constrained to length three cannot have only two unit-length children:
their upper sum is two. An incompatible root refuses the entire declared
forest. Cycles, shared children and undeclared ownership are outside this
forest theorem and are refused by the consumer rather than approximated.

## Nonclosure, marginal repair and finite draws

For three nonnegative component standard deviations, define the exact deficit
`delta = max(0, largest - sum_of_the_other_two)`. Their total-error standard
deviation is at least `delta`, so its variance is at least `delta²`; equality
is attainable by collinear vectors. A constant total is incompatible when
`delta > 0`. If only the three marginal magnitudes may each change by at most
`epsilon`, the triangle deficit can decrease by at most `3 epsilon`. The exact
threshold for repairing this *three-marginal triangle* is `delta/3`: decrease
the largest and increase the other two by that amount. It does not guarantee
that other subtree constraints or a provider rounding model are satisfied.

The existing [conditional joint-covariance result](../../reports/science/publication-correspondence/pft-crosswalk/joint-covariance/refusals.csv)
records window 14/grid 2356 with ET, ST and OL magnitudes
`203.444207379733`, `0.275803406567034` and `0.418745198241376`. Taken as
exact common-unit standard deviations, its deficit is
`20274965877492459/100000000000000`; the nonclosure-variance lower bound is
`411074241333483557970885601866681/10000000000000000000000000000` and the
three-marginal uniform repair threshold is
`6758321959164153/100000000000000`. These are conditional consequences of the
retained row, not observed nonclosure, an inferred rounding error, or proof of a
full repaired hierarchy. The retained result identifies the underlying source
as Fyfe et al. (2021), PANGAEA dataset [937075](https://doi.pangaea.de/10.1594/PANGAEA.937075),
licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

An equally weighted empirical covariance from `n` centered draws has rank at
most `n-1`. The planar Gram witness has rank at most two, and can be realized
as the population covariance of three unconstrained centered draws: choose two
orthogonal, zero-sum columns in `R³` with squared norms three, and multiply them
by the vector coordinates. Rescale for a sample-covariance convention. Two
draws allow rank at most one; three unit vectors summing to zero require rank
two, because three signs `±1` cannot sum to zero. Thus a real PSD existence
certificate does not establish feasibility for an assumed two-draw model. The
three-draw construction does not ensure nonnegative bounded compositions,
specified means, observed source draws or source correctness.

The [independent tests](../../packages/bijux-pollenomics-dev/tests/essd_reproduction/pft_covariance/test_laminar_construction.py)
exercise actual consumer decisions and explicit synthetic planar Gram and
three-draw witnesses. They and this prose proof do not constitute a checked
Python-to-Lean refinement or verify ecological premises.
