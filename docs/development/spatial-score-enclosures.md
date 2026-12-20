# Spatial prediction score enclosures

The spatial prediction scorer accepts a separate interval for each represented
pollen component. The interval calculation admits their Cartesian product, so
it may be wider than the range over closed compositions. It bounds the
mathematical scores and the maintained host score operations, then propagates
outward bounds through the equal-place means and pairwise differences. A range
containing zero remains numerically unresolved. The point scorer is unchanged.

The implementation uses the exact rational value of each finite binary64
input and directs conversion of each subtraction, sum and quotient. Square
roots are bracketed by adjacent floats and checked by squaring the bounds.
The nonnegative component intervals bound the exact Euclidean norm, and two
representable steps allow for the documented error of `math.hypot` at both
endpoints and in a score evaluation. Aggregate sums allow one additional
representable step for the possible double rounding documented for `math.fsum`.
The assumptions about [`math.hypot` and `math.fsum`](https://docs.python.org/3.11/library/math.html#math.hypot) follow the Python library documentation.
The declared calculation assumes IEEE-754 binary64, round-to-nearest
half-even, monotonic arithmetic and the Python 3.11-or-later `hypot` error
bound. The runtime checks the Python startup float profile; it cannot detect a
subsequent change to the process floating-point environment. On unsupported
arithmetic or an unbracketed square root the calculation refuses.

These are arithmetic enclosures for supplied component bounds, not uncertainty
from source observations, physical validation or evidence of a scientific
ranking. Historical score packets and their original uncertainty bounds retain
their own identities and are not replaced by these calculations.
