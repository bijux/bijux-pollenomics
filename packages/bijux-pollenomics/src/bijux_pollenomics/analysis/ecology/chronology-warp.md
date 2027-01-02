# Conditional age-depth reparameterization

This is a synthetic identity, not a qualified chronology or empirical claim.
Let the source identity be `synthetic-depth-ramp`, with raw depths z=0, 1/2,
1 and 2 in arbitrary depth units. Age t is in a common positive BP-year unit;
τ(z)=z is the baseline age-depth map and x(t)=t/2 is a dimensionless cover
trajectory on [0,2]. Positive age-depth slope means greater depth is older;
calendar years in the opposite orientation reverse inequalities. A physical
application must establish the depth units, datum, age scale, observation law,
source rights and permitted age-depth support before using this construction.

For any strictly increasing bijection h on the same time interval, define
τ′=h∘τ and x′=x∘h⁻¹. Then x′(τ′(z))=x(h⁻¹(h(τ(z))))=x(τ(z)) at every
admitted depth. The finite Lean proposition proves this composition identity
from the left-inverse premise; it does not prove a historical symmetry or
identify ecological dynamics. The exact piecewise-linear consumer checks that
both clock axes increase strictly, the endpoints remain fixed and requests
lie inside support. It uses rational arithmetic without rounding.

Take h(0)=0, h(1/2)=3/4, h(1)=1 and h(2)=2, linear between knots. Its
segment slopes are 3/2, 1/2 and 1, within the declared [1/2,3/2] age-per-depth
range. It preserves a fixed dated midpoint τ(1)=1 yet changes the event at
z=1/2 from 1/2 to 3/4 BP. By contrast h(0)=0,h(1)=3/2,h(2)=2 violates that
midpoint anchor, and it violates a separately imposed maximum slope of 1.
An anchor can reduce but need not remove the family of admissible warps.

Strictly increasing clocks preserve event ordering: if z₁<z₂, then τ(z₁)<τ(z₂)
in BP, corresponding to the opposite chronological order in calendar time.
They do not preserve durations: the duration between z=1/2 and z=1 changes
from 1/2 to 1/4 BP-year units. They also need not preserve the unweighted
cover-time integral: ∫₀² x(t)dt=1, while ∫₀² x(h⁻¹(t))dt=15/16. This follows
from substitution on each segment, `dt=h′(z)dz`; the joint cover/clock pairs
must remain paired. A discontinuous hiatus, noninvertible segment, reversal of
stratigraphic order or reworking is outside this continuous argument.
Two independently dated cores with no shared age anchor can swap the relative
BP order of their events even when each core's depth order is preserved.

If y(z)=x(τ(z)) and τ′(z)>0, the chain rule gives
`dx/dt|τ(z) = y′(z)/τ′(z)` in cover per BP year; the corresponding rate per
forward calendar year has the opposite sign. For the joint derivative family
{(y′,τ′)=(1/2,1/2),(1,2)}, the exact range is [1/2,1]. Combining the marginal
extrema independently would incorrectly enlarge it to [1/4,2]. Missing,
zero or reversed age-depth derivatives are refused; neither those rates nor a
hiatus duration are inferred from a source without independent evidence.
See #2116 and #2554 for chronology-specific support and rate assumptions.

For an explicit endpoint-uncertain joint family, use two complete scenarios:
identity clock with depth profile y(z)=z/2 and depth endpoint 1; or the anchored
warp above with depth profile y(z)=z/4 and depth endpoint 2. The second
scenario has calendar trajectory x′(t)=h⁻¹(t)/4. Their exact integrals are 1/4 and 15/32
cover-years, so the finite family's sharp range is [1/4,15/32], attained by
the first and second scenarios respectively. Both cover and clock slopes are
paired with their own endpoint; the actual elapsed BP endpoints are 1 and 2.
The checker integrates each segment only up to its scenario endpoint. Mixing
marginals would admit 1/8 or 15/16, neither of which is in this two-scenario
family. These are admissible controls, not a claim that a real core has either
endpoint or rate. Empty families, nonphysical cover and endpoints outside the
clock support are refused.

The same histories can be expressed in the opposite depth coordinate u=2−z.
To integrate toward increasing BP age, traverse u from 2 to 1 in the first
scenario and from 2 to 0 in the second: both `du` and `dτ/du` are negative,
so their product remains positive. An independent exact checker integrates
linearly interpolated cover in BP-age coordinates by trapezoids on the retained
knots; it reproduces 1/4 and 15/32 without calling the original integral
routine. It refuses a depth-direction change, equal or decreasing BP ages in
the supplied traversal, and nonphysical cover. Reversing a coordinate is not
evidence that a physical core has reversed stratigraphy. A hiatus and a
noninvertible segment require separate models and are not certified here.
