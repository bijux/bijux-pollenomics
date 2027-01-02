# Conditional geometry and receiver bounds

Let A and B be measurable finite-area source supports in one coordinate
system, and let the common nonnegative density f at receiver u satisfy
f ≤ K on their union. Cancellation on the intersection gives
`|∫A f − ∫B f| ≤ K μ(A △ B)`. Equal areas do not imply equal integrals:
two disjoint unit cells with densities one and two differ by one. K must
have compatible deposition-per-area units and be established over the
union; coordinate and area units must be comparable.

For fixed B, vegetation 0 ≤ v(x) ≤ 1, and a nonnegative kernel satisfying
`|k(x,u) − k(x,v)| ≤ L(x) ||u−v||`, integration gives the receiver bound
`||u−v|| ∫B v(x)L(x) dx ≤ ||u−v|| ∫B L(x) dx`. A uniform constant L
instead gives `L ||u−v|| ∫B v(x) dx`. These inequalities require the bound
over the stated receiver domain and integrability; singular or unbounded
kernels do not inherit a finite bound. When both source and receiver change,
use deposition over B at u as the common intermediate. The sum of its
geometry and receiver bounds bounds the complete discrepancy.

`geometry_bound.py` is an exact rational finite-cell certificate using that
intermediate. Its cell labels, nonnegative kernel values, physical areas,
source membership, vegetation fractions, a disjoint measurable partition and
receiver regularity constants are caller-owned assumptions. Endpoint consistency is checked, but cannot
establish regularity between endpoints. A missing receiver bound withholds
the combined result. Only an explicitly synthetic Cartesian unit, with its
corresponding squared area unit, is admitted. Other coordinate systems are
refused rather than guessed. An exact finite calculation is not a quadrature enclosure for a
continuous kernel or evidence of historical shorelines.

The synthetic tests are reproducible against this repository revision. For
a common unit-area cell of density two and an added cell of area 1/10 at
that same density, the discrepancy and symmetric-difference bound both equal
1/5. Separate controls cover equal-area, disjoint cells with different
densities; unchanged support; receiver displacement with overlapping support;
and absent or contradictory regularity. Applying the result to a maintained
receiver requires a qualified geometry, compatible source and receiver units,
and a valid kernel bound over the entire positional uncertainty interval.
One synthetic control binds the full support to the maintained exact midpoint
receiver in `inverse_certificates/midpoint_transport.py` (Git blob
`769320833d80aa738b9025976480b1abac851cd4`, SHA-256
`a39342f59a7ae7594e767326769090790918380eeb95d8dfb2d149ca9aeb6ea5`):
two half-unit cells give deposition 5/16, and removing the second changes it
by 9/32. The independent `geometry_check.py` reconstructs that finite
certificate and rejects a modified bound. A position-family control with
`k(z)=1+z` checks the certified maximum distance 1/2 at positions 0, 1/4,
and 1/2. The distance denotes a declared bound for the whole location set;
checking endpoints alone does not establish the required regularity.
