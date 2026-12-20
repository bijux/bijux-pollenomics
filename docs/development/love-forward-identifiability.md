# Conditional LOVE forward identifiability

Fix ordered taxon and ring identities, regional deposition `B_i>=0`, positive PPE `p_i`,
nonnegative ring kernels `K_ji`, and terrestrial fractions `f_j` in `[0,1]`.
For one closed local-cover vector `x`, the maintained homogeneous profile has
`a_i = p_i sum_j(f_j K_ji)`, `m_i=B_i+a_i x_i`, positive total
`T=sum_i m_i`, and predicted pollen `y_i=m_i/T`. These are represented
inputs, not an assertion that the caller-supplied axis mapping, coefficients or regional source are known in
nature. The exact rational analysis requires named, aligned axes and a closed
nonnegative cover; the maintained numerical consumer uses binary64 arithmetic.
An exact forward witness carries the immutable profile, both named axes, cover,
response and pollen values together; it does not authenticate the caller
identities or source truth.

If every `a_i>0`, the map is injective on the closed simplex wherever `T>0`.
Indeed, `x_i=(T*y_i-B_i)/a_i`, and summing `x_i=1` yields

```
T = (1 + sum_i B_i/a_i) / (sum_i y_i/a_i).
```

The denominator is positive for a closed nonnegative `y`; a proposed `y` is
admitted only if the resulting nonnegative closed `x` reproduces it. A single
zero coefficient does **not** automatically destroy identifiability: if
`a_j=0` and `B_j>0`, then `y_j=B_j/T>0` identifies `T=B_j/y_j`, all other
cover coordinates follow, and closure determines `x_j`. An inconsistent
anchor is refused. These are sufficient conditions, not an exhaustive
classification of all boundary-constrained cases.

If at least two `a_i` are zero and their combined hidden cover is positive,
shifting a positive amount between those zero-response axes changes `x` but
leaves every mass and `y` unchanged: the difference is proportional to
`e_j-e_k`, which lies in the nullspace of `diag(a)` and sums to zero. The witness requires the nonnegative
simplex and positive total; it does not claim a feasible shift when all hidden
cover is zero. One zero coefficient with zero regional background can also be
nonidentifiable: with all background zero, multiplying active covers by a
factor in `(0,1)` and putting the remainder in the zero-response taxon scales
all positive masses equally. This is one conditional witness, not a claim for
every feasible boundary. Its zero predicted component makes the maintained
log-Euclidean objective infinite for the tested nonnegative observations.

For positive scale `c`, replacing one taxon's PPE by `c*p_i` and all its ring
kernels by `K_ji/c` preserves `a_i` and the predicted pollen **when the
regional vector is held fixed**. If an additional positive abundance-density
factor is posited inside that same product, its reciprocal tradeoff is another
conditional parameterization; the maintained consumer does not independently
measure that factor. Upstream regional deposition, geometry and support may
depend on these quantities, so this identity is not a claim of physical
nonidentifiability under every complete model or evidence of a bad estimate.

The maintained `optimized.tf` objective compares log predicted pollen with
`observed + 0.001` on the same ordered taxon axis. Identical positive predicted
vectors therefore give the same finite objective for the same valid observed
vector; equal objective alone does not imply equal predictions or global
optimality. The tests exercise the actual forward and objective owners and a
hash-pinned retained objective reference, while keeping zero-support/infinite
results distinct. Source and scientific validity are not proved by those
checks.

For the GPM kernel at fixed positive turbulence `nu`, survival at distance `r`
is `exp(-4 v r^(nu/2)/(nu*u*sqrt(pi)*c))`: at a positive distance with exact
survival strictly between zero and one it identifies the combination `v/(u*c)`
but not fall speed `v`, wind `u`, and diffusion `c` separately. At zero
distance survival is one and identifies none of them. If `nu` is also unknown,
two distinct positive distances with nondegenerate exact survival values
identify the exponent from the ratio of their negative logarithms, after which
the coefficient follows; individual `v`, `u`, `c` remain confounded. Unit
and geometry assumptions must remain fixed. The source-bound example pins the
BÖKE request and declared static-basin protocol, takes its named taxon,
collection unit, metres and metres-per-second speeds, and compares explicitly
rescaled represented parameters through the actual GPM owner. It does not
authenticate an ancient basin, empirical wind, continuous receiver, or
physical parameter estimates. Diffusion and turbulence retain the source
parameter convention; no independent unit conversion or measurement is
asserted. Inexact/underflowed numerical observations are not covered by the
exact inversion argument.
