# Conditional receiver-shape response bounds

Let `(D,μ)` be a finite **atomless** measure space, `f:D→R` a bounded
measurable deposition field, and receiver area `a∈[0,μ(D)]`. For an interior
area choose a threshold `c` with
`μ({f>c})≤a≤μ({f≥c})`. The maximum of `∫_S f dμ` over all measurable
sets with `μ(S)=a` is attained by `{f>c}` plus a measurable part of `{f=c}`
of the remaining area. Atomlessness permits that partial choice. For any
competing `S`, integrating `(f−c)(1_S−1_S*)` shows it is nonpositive:
above the threshold the optimal set includes every point, below it excludes
every point, and the equal-area term involving `c` cancels. The minimum
uses the corresponding lower level sets, equivalently apply the argument to
`−f`. At zero or full area the empty or full set suffices. A requested area
outside that range is infeasible. If `f` is constant, every feasible shape
has the same integral. Atoms or shape constraints need their own argument.

An exact synthetic check takes `D=[0,1]`, `f(x)=x` and area `a`. The
minimum integral is `a²/2`, attained by `[0,a]`; the maximum is `a−a²/2`,
attained by `[1−a,1]`. At `a=1/2` they are `1/8` and `3/8`, respectively.
If only intervals `[l,l+1/2]` with `l∈[0,1/4]` are physically admitted,
their normalized responses are in `[1/4,1/2]`. The unconstrained maximum
normalized response `3/4` is not attainable in this smaller geometry family.
No inference about an actual shore follows from either family.

## A bounded moving two-dimensional receiver

Let `E(a,b)={(x,y):x²/a²+y²/b²≤1}`, with semiaxes independently in the
closed rectangle `[1,2]×[1,2]` in the same declared length unit. The
synthetic response field is `f(x,y)=x²+y²`, bounded by 8 on the containing
square. The unit-disk substitution `x=au`, `y=bv` gives area `πab` and
integral `πab(a²+b²)/4`. Hence the **positive-area normalized** response
is `(a²+b²)/4`. It is increasing in each positive semiaxis, giving the exact
global range `[1/2,2]` at the admitted circles `(1,1)` and `(2,2)`. The
perturbed noncircular ellipse `(1,2)` gives `5/4`.

The whole continuous family is treated analytically; it is not a finite
shape grid. The moving-boundary integral and denominator are evaluated by
an exact change of variables, with the common positive `πab` canceling
symbolically, so there is no shape-discretization or denominator-rounding
error in these rational controls. This is not a numerical enclosure for an
arbitrary rasterized shoreline. A zero semiaxis makes the denominator zero
and is refused. A shape outside the rectangle is not part of the stated
global bound; the basic ellipse evaluator alone does not certify membership.

No historical Swedish basin geometry, shoreline uncertainty or deposition
field has been qualified for these examples. The bathtub optimum need not
represent a geologically possible lake, and neither exact shape range is an
empirical reconstruction. Coordinate qualified geometry and shoreline
changes with #2589 and #2718.
