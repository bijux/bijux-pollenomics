# GPM scaling and historical lake annuli

For positive fall speed `v`, diffusion `c`, turbulence `nu` and wind `u`,
the maintained GPM survival curve is `S(r)=exp(-a*r^p)`, where `p=nu/2`
and `a=4v/(nu*u*sqrt(pi)*c)`. For any positive spatial scale `s`,
`S(s*r; v,c,nu,u)=S(r; v*s^p,c,nu,u)`. More generally, at fixed `nu` the
curve is determined by `v/(u*c)`: multiplying both `v` and either `u` or `c`
by the same positive factor preserves it. These exact-real identities do not
identify the separate physical parameters. Changing `nu` changes the power and
is not generally absorbed by one fixed coefficient over all radii. Runtime
binary64 evaluations and the sampled LOESS representation have separate
rounding and approximation behavior.

For a point receiver and `0<r1<r2`, put `A=r1^p` and `B=r2^p` with
`0<A<B`. The annulus response is `D(a)=exp(-a*A)-exp(-a*B)`. Its derivative
is `-A*exp(-a*A)+B*exp(-a*B)`, which is positive exactly when
`a < log(B/A)/(B-A)`. Thus it has one interior maximum at that coefficient,
and tends to zero at both positive-parameter extremes. Fall speed varies
proportionally with `a`, while wind or diffusion vary inversely when the other
parameters stay fixed. If `r1=0`, the response instead increases toward one
and has no finite interior maximum. The code reports a binary64 approximation
to the formula and refuses unresolved powers; it does not certify rounding
error. This point-receiver statement does not establish the extrema of a
finite circular receiver or select a physical parameter value.

The historical lake consumer samples a curve at a geometry-determined grid
`r_i`, computes represented midpoint weights `w_i`, separately evaluates the
curve at `2R` and at the declared regional cutoff, and multiplies by annulus
area `A`. In exact real arithmetic over those represented samples its value is

```
A * (sum_i w_i * abs(f[i+1]-f[i]) + f(2R) - f(cutoff)).
```

For two curves captured on the *same* grid, let `e_i=abs(f_i-g_i)`, and
let `e_outer` and `e_cutoff` be the errors from their separately captured
endpoint evaluations. The reverse triangle inequality gives

```
abs(F(f)-F(g)) <= A * (sum_i abs(w_i)*(e_i+e_{i+1})
                        + e_outer + e_cutoff).
```

This remains valid if either curve has reversed or nonmonotone increments.
The diagnostic admits `0 < step <= point radius < basin radius`, positive
represented area, nonnegative cutoff and a bounded grid. It reuses the actual
historical grid and midpoint formulas, checks both captured grid identities and
the separate endpoint distances, and uses exact rational arithmetic after the
binary64 samples and weights have been captured. Receipts bind those represented
values and geometry; they do not authenticate a curve's source or an empirical
error envelope. Calls are sequential, so a stateful curve is not an atomic
snapshot. The bound concerns the stated sampled functional only: it does not
bound the host's binary64 rounding, LOESS approximation, any later nonlinear
normalization, a continuous-receiver quadrature, cutoff error outside the
specified evaluations, or physical model validity. The point receiver's zero
quadrature estimate is likewise not a floating-point error bound.
