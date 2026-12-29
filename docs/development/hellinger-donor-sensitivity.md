# Conditional Hellinger donor sensitivity

The following statements concern a finite set of donors with nonnegative,
closed compositions `p_j` on a common taxon axis. Let `u_j` be the componentwise
square root of `p_j`, let nonnegative weights `w_j` sum to one, and put
`a = sum_j w_j u_j`. The Hellinger barycentre is `a_k² / ||a||²` for each
taxon `k`. Since at least one weight is positive and each `u_j` is a nonnegative
unit vector, `a` is nonzero. These are conditional mathematical properties,
not claims about donor representativeness or the accuracy of a spatial model.

## Gaussian scale and remote targets

For fixed nonnegative distances `d_j`, the ideal Gaussian weights are
proportional to `exp(-d_j² / (2s²))` with scale `s > 0`. Dividing all weights
by the nearest donor's unnormalized weight leaves the prediction unchanged.
If `m` donors share the exact minimum distance, their relative weights are one;
every other relative weight tends to zero as `s` tends to zero. The weights
therefore tend to `1/m` on the nearest tie and zero elsewhere. As `s` tends to
infinity, every unnormalized weight tends to one, so the weights tend to equal
weights on all donors. Continuity of the square-root barycentre transfers both
weight limits to the corresponding predictions.

For an ideal Euclidean remote-target example, let fixed donor positions be
`x_j`, target `R u` with unit vector `u`, fixed scale `s`, and `R` tend to
infinity. Expanding the squared distances gives a common `R²` term and a
relative factor `exp(R u·x_j / s² - ||x_j||² / (2s²))`. Only donors maximizing
`u·x_j` retain limiting mass. For a tied maximum, their limiting relative
weights are `exp(-||x_j||² / (2s²))`; tied leading projections need not give
equal weights. The limit can change with direction. This is an unbounded
Euclidean thought experiment, not an infinite-distance limit for great-circle
distances on a finite Earth.

The [maintained Hellinger producer](https://github.com/bijux/bijux-pollenomics/blob/main/packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/spatial/hellinger.py) subtracts
the nearest squared distance and refuses when a positive relative or normalized
weight is lost to binary64 underflow. It may therefore refuse finite inputs on
a path whose ideal mathematical limit exists. The limit is not a promise that
arbitrarily small scales or remote distances are executable, nor an endorsed
extrapolation policy.

## Donor deletion

Delete donor `r` with weight `w_r < 1` and renormalize the rest. Put
`b = a - w_r u_r`. Nonnegative roots and positive remaining total weight make
`b` nonzero. The new component is `b_k² / ||b||²`; the exact change from the
full barycentre is this value minus `a_k² / ||a||²`. Deleting all positive
weight leaves no barycentre. Depending on the deleted donor's composition,
a component can increase, decrease or remain unchanged: no direction follows
from its weight alone. The formula is conditional on retaining the same taxon
axis and does not assert that a deletion is scientifically permissible.

## Restricting a taxon panel

For panel `S`, let `m_j = sum_{k in S} p_jk` be each donor's retained mass.
When each contributing donor has positive `m_j`, its restricted and reclosed
root vector is `u_j,S / sqrt(m_j)`. Multiplying its original weight by
`sqrt(m_j)` makes the weighted root sum proportional to the restriction of
`a` to `S`. Thus these adjusted weights guarantee equality between prediction
before restriction and reclosure and prediction after donor restriction. Other
weights can also agree in special cases, such as identical reclosed donors. A
zero-mass donor cannot itself be reclosed; a zero-weight donor may be omitted, while a
positive-weight zero-mass donor contributes nothing to the restricted root
sum. Nonzero total panel support is required. These identities hold for
arbitrary nonnegative real roots, independently of the narrower finite
integer-root [checker](hellinger-panel-reweighting.md).

Keeping the original donor weights after reclosure need not give the same
result. Nor do the predictions at zero and infinite scale enclose every
intermediate-scale component. With squared distances `0, 1, 4`, donors
`(0,1), (1,0), (0,1)`, and `t = 1/(2s²)`, the first component is `1/5` at
`t = 0` and tends to zero as `t` tends to infinity. At `t = log(4/3)`, the
unnormalized weights are `1, 3/4, 81/256`, and that component is
`36864/150433`, strictly greater than `1/5`. Continuity and the strictly lower two
endpoint limits therefore guarantee at least one interior maximum. The actual
routine is tested at this finite scale; this interior excursion is not a confidence interval or an
empirical error bound.

The numerical controls exercise the maintained producer with synthetic inputs.
They do not prove Python-to-Lean refinement, exact binary64 limits, physical
transport, source authenticity, or scientific validation.
