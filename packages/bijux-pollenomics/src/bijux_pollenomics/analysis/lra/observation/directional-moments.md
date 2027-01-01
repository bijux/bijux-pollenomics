# Synthetic directional receiver moments

Use a normalized annular radial measure `2r dr/3` on `1≤r≤2` and normalized
angular measure `dφ/(2π)`. The explicitly truncated source is
`f(r,φ)=1+a cos φ+b cos 3φ`, independent of radius, with rational coefficients
satisfying `|a|+|b|≤1`; this sufficient condition ensures `f≥0`. Its first
cosine moment is `a/2`. With orientation θ, use the nonnegative receiver kernel

`Kθ(φ)=1+[cos φ cos θ+cos 3φ(cos θ+cos 3θ)]/3`.

The bracket magnitude is at most 3, so `Kθ≥0`. Orthogonality gives the
normalized observation `1+[a cos θ+b(cos θ+cos 3θ)]/6`. The second source
coefficient contributes through two orientation terms; the resulting sampled
observation blocks are not assumed independent. For θ=0,π the rows multiplying
`(a,b)` are `(1,2)` and `(-1,-2)`, rank one. For θ=π/3 an additional row
`(1/2,-1/2)` makes rank two. On the unrestricted coefficient plane a named
linear moment is identified exactly when its coefficient row belongs to the
observation row span. Under nonnegative-field constraints a smaller feasible
fiber can sometimes identify more; the finite candidate checker enumerates
that fiber explicitly rather than claiming full rank is necessary there.

The admissible fields `(a,b)=(1/2,0)` and `(0,1/4)` have identical 0,π
observations `(13/12,11/12)` but first moments `1/4` and `0`. The extra π/3
receiver separates them. Both satisfy the nonnegative bound. Invalid fields,
duplicate receivers and incompatible observations are refused or returned as
an empty finite fiber as appropriate.

Truncation error is separate from finite rank: if an unmodelled source residual
has normalized `L¹` norm at most ε and the stated kernel obeys `|Kθ|≤2`, its
observation error is at most `2ε`. Without a qualified residual bound, finite
rank alone does not identify the complete field. This analytical example does
not establish historical winds. Actual use requires independently supported
source support, directional transport, receiver orientations and uncertainty.
