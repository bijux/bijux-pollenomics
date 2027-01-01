# Conditional chronology-mixture moments

A finite joint state specifies nonnegative weights summing exactly to one and,
for each chronology component, independently established bounds on the two
integrals of an ecological output `q(T)` and its square. Every component bound
must include integration and tail error. The implementation checks the shape and
basic consistency of these claims; it cannot establish that an external
integrator actually produced valid bounds. An unbounded or unqualified tail is
refused. Exact rational arithmetic introduces no additional rounding error.

For each joint state, weighted endpoint sums enclose the two mixture moments.
If the first moment lies in `[a,b]`, its square lies between zero (when the
interval crosses zero) or the smaller endpoint square, and the larger endpoint
square. Subtracting those opposite square bounds from the second-moment bounds
and intersecting with nonnegative variance yields an outer enclosure. It need
not be sharp because the extrema of the two moments can be dependent. Finite
alternatives are returned separately; uncertain weights are represented by
explicit, normalized joint alternatives, not by arbitrary combinations of
marginal weights. No probabilities over these alternatives are implied.

As a synthetic analytic control, let the chronology be uniformly distributed on
`[0,1]` in one component, fixed at `1` in the other, with equal weights and
`q(T)=T²`. The exact component moments are `1/3` and `1/5`, and `1` and `1`;
the mixture has mean `2/3` and variance `7/45`. The tests admit independently
checked rational enclosures around the first component's two integrals. A
second control has equally weighted chronology points 0 and 2, for which the
mean of `q` is 2, variance 4, and `q(E[T])=1`.

These are synthetic calculations, not evidence of a pollen chronology or a
valid posterior model. A maintained ecological consumer requires the actual
joint chronology components, normalized weights, output definition, certified
within-component integration bounds and a tail bound before this calculation
can be interpreted for it. Numerical enclosure does not establish the validity
of those inputs.
