# Conditional forcing duration and ecological maintenance

The finite control model is `x[t+1] = a x[t] + u[t]`, with exact rational
`0 ≤ a ≤ 1`, a caller-specified finite initial region and finite nonnegative
forcing choices for each unit-duration period. A complete enumeration returns
an attaining schedule with the fewest periods of nonzero forcing whose final
state lies in the stated closed target interval. An empty result means only
that the represented family is infeasible; exceeding the search cap is an
explicit refusal, not a lower-bound certificate for an incomplete search.
For initial 0, `a=1`, actions `{0,1}` and three periods, reaching 2 requires
exactly two forced periods; 4 is unreachable and 0 needs no forcing.

A separate switching model uses `0 ≤ a < 1`, positive amplitude `b` and
binary actions. Its state is a nonnegative dimensionless openness index, not a
physical cover fraction, so its synthetic values may exceed one. For any finite periodic action sequence, the code solves
`x₀ = b Σ a^(T−1−i)uᵢ/(1−aᵀ)` exactly and checks every point of the orbit
against an explicitly chosen maintained-open threshold. Because `aᵀ<1`,
the period map is a contraction and the orbit is globally attracting for this
fixed schedule. Summing the recurrence over one period gives
`b Σu = (1−a)Σx`, hence a maintained state `x≥h` requires duty at least
`(1−a)h/b`. This bound concerns the declared binary forcing, not necessarily
cultivation or a historical cause. With `a=1/2`, `b=1`, and alternating
forcing, the stable orbit is `(2/3,4/3)`, duty is `1/2`, and threshold `2/3`
implies a lower bound `1/3`. No forcing tends to zero and cannot maintain a
positive threshold; constant forcing can maintain the fixed point 2. Other
forcing mechanisms may give the same state.

The controls are synthetic. Independent equations, ecological parameters,
time units, relevant vegetation observations and evidence distinguishing human
from natural forcing are needed before a source application. Reachability does
not identify an actual schedule or prove human causation.
