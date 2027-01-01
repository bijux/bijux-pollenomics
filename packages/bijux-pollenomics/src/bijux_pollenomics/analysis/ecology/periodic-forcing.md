# Conditional periodic ecological response

On the complete invariant state space `[0,1]`, let open-land fraction satisfy
`x'=r(u(t)-x)` with `r>0` and targets `u₁,u₂ ∈ [0,1]` constant for positive
durations `d₁,d₂` and repeating with period `T=d₁+d₂`. Each constant-target
flow is `u+(x₀-u)exp(-rt)`, a convex combination that preserves `[0,1]`.
The period map is an affine contraction with factor `exp(-rT)<1`. The Banach
fixed-point theorem gives exactly one periodic solution and attraction at
period boundaries for every admitted initial state; continuity of the flows
extends convergence within the period.

Integrating `x'=r(u-x)` over that orbit gives the exact mean
`(u₁d₁+u₂d₂)/T`, so its rational lower and upper bounds coincide. Under input
uncertainty, evaluate each jointly admitted parameter tuple separately; no
probability law is implied. The implementation evaluates orbit values in
floating point, not with directed-rounding certificates; the mean is exact.
The period map and its fixed point use convex combinations, preserving the
declared unit interval for admitted numerical inputs. Season weights are
evaluated with `expm1` to retain small positive exponents. An out-of-domain
rounding result is refused rather than silently clipped. Extremely small or
large season exponents outside finite positive floating-point representation
or subnormal exponents are also refused because their ratio may lose material
precision on conversion from the rational model inputs; this does not alter
the exact rational orbit mean.

The test with `r=1`, equal seasons and targets 0 and 1 has mean 1/2. Doubling
the period while halving `r` gives the same phase-sampled values and mean,
showing that those samples alone do not determine the physical period. If
`r=0`, every initial point is fixed and the period map is not contractive;
a target outside `[0,1]` need not preserve that state space. Both are refused
by the specified model. Historical land-use timing, disturbance intensity and
source-qualified seasonality remain unknown; annually aggregated pollen alone
may not resolve rotations or within-year timing.
