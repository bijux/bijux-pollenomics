# A conditional Mellin-domain inverse

This is an analytic synthetic model, not a claim that a Swedish lake supplies
measurements across scales. Let radial scale and source radius be positive,
made dimensionless by the same stated length unit, and use Haar measure
`dr/r`. The source space is `L²((0,∞), dr/r)` and the scale observation is
also in `L²((0,∞), ds/s)`. Put `g(t)=f(eᵗ)` and `h(t)=k(eᵗ)`; require
`h∈L¹(R)∩L²(R)`. Observations are modeled on the complete scale continuum
`s∈(0,∞)` by

`y(s)=∫₀∞ k(r/s) f(r) dr/r`.

With `u=ln s` and `t=ln r`, this is `y(eᵘ)=∫h(t−u)g(t)dt`, or convolution
of `g` with `ȟ(t)=h(−t)`. The Mellin convention is
`M f(ξ)=∫₀∞ f(r) r^(−iξ) dr/r`, first on integrable sources and then by
Plancherel extension. Therefore `M y(ξ)=ĥ(−ξ) M f(ξ)` almost everywhere.
The convolution operator is bounded on `L²` by Young's inequality.

If the multiplier `ĥ(−ξ)` is nonzero almost everywhere, equality of two
complete `L²` observation functions implies equality of their transforms,
then equality of the source functions almost everywhere. If its zero set has
positive measure **and** contains a nonzero transform admitted by the source
space, that transform yields a null mode. A null mode in unconstrained `L²`
does not automatically satisfy nonnegative cover or source-support rules.

For the concrete even kernel `h(t)=exp(−|t|)`, direct integration over the
two half-lines gives `ĥ(ξ)=2/(1+ξ²)>0`. Thus the complete-scale operator is
injective. Its multiplier tends to zero, however: normalized source transforms
supported in `[n−1,n+1]` have output norm at most
`2/(1+(n−1)²)`, tending to zero. The inverse is consequently not uniformly
bounded on the full range. Exact rational multiplier controls and a truncated
integral check are executable. The finite truncation tail is mathematically
bounded by `2 exp(−R)`; the evaluated floating-point result is not an
outward-rounded numerical enclosure.

For a separate null control, define a bounded multiplier equal to 1 on
`[-3,-2]∪[2,3]` and zero elsewhere. It is the Fourier transform of a real
`L²` kernel, not generally an `L¹` kernel. In this separate example the
operator is defined as a bounded `L²` Fourier multiplier rather than invoking
Young's `L¹` convolution bound. A nonzero transform supported on `[-1,1]` lies in its zero set,
so the corresponding real `L²` source is invisible. The code checks the
positive-measure support condition on exact finite intervals; a shared endpoint
alone has measure zero. This control is not an exponential kernel.

The conclusion changes with the admissible family. A compactly supported
log-radius source has an entire Fourier transform; for a nonzero multiplier
on an open frequency interval, such a source cannot have an arbitrary
band-limited null mode. Physical finite radial support and nonnegative cover
must be analyzed on their own feasible set. Restricting observations to a
finite scale range or finite set does not provide the complete transform used
above; the theorem does not establish uniqueness in those experiments.

The maintained `bijux_pollenomics_lra.dispersal.receiver_annulus` computes a
conditional circular-receiver response for specified physical arguments and
returns an estimated quadrature error, not independently qualified
continuum-of-scale observations. The identity of its physical operator with
this multiplicative convolution, its weighted-space assumptions and an
independent scale-observation source are not established. Consequently no
national or one-lake identifiability claim follows. See #2613 and #2550.
