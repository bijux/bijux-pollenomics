# Dated-control constraints on a sedimentation breakpoint

On depth `0 ≤ z ≤ D`, use one shared breakpoint `b ∈ [0,D]`, a fixed age
`a₀` at the surface and positive, fixed age-per-depth slopes `s₁` and `s₂`:

`a(z) = a₀ + s₁ min(z,b) + s₂ max(0,z-b)`.

Depth and age units must be supplied consistently; increasing age with depth
is an explicit orientation assumption. For `b ≤ z` each control constrains the
affine expression `a₀ + s₂z + (s₁-s₂)b`; for `b ≥ z` it constrains the
constant `a₀+s₁z`. The exact rational checker intersects each such condition
with the same breakpoint set, retaining closed endpoints and combining only
overlapping intervals. Thus each returned breakpoint satisfies every supplied
age interval simultaneously. Empty output means that this particular model
and fixed slopes have no jointly feasible breakpoint. Boundaries `b=0` and
`b=D` represent a zero-width segment. Equal slopes make the breakpoint
unidentified, not evidence of a physical transition.

For a synthetic depth domain `[0,3]` and slopes 1 and 2, the dated values
`a(1)=1`, `a(2)=2`, `a(3)=4` identify `b=2`, exactly at a dated control.
Replacing the last value with `[4,9/2]` gives the exact feasible interval
`[3/2,2]`; an additional incompatible date makes it empty. With only endpoint
ages `a(0)=0`, `a(2)=2`, slopes `(1/2,3/2)` and breakpoint 1 or slopes
`(3/4,7/4)` and breakpoint `3/2` are two distinct admissible histories. This
shows why the fixed-slope sufficient configuration is not a universal minimum
for unknown rates. Nonpositive slopes and controls outside the domain are
refused. Interval controls represent sets, not probability distributions.

These are exact synthetic certificates. Applying the calculation to a core
requires source-qualified physical depths, age intervals and units, a justified
orientation, admissible slope and breakpoint families and an assessment of
hiatuses. A mathematical breakpoint alone is not evidence of a sediment event.
