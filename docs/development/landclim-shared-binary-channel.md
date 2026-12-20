# Shared binary transition channel for represented LandClim margins

`source_panel(repository, first=..., second=...)` in
`bijux_pollenomics_dev.landscape_history.landclim.shared_channel.source`
reconciles the maintained published-cell source and selects the fixed
recent-window cohort through the turnover consumer. It returns an immutable
account with ordered window and cell identities, source and calculation
SHA-256 receipts, and an exact conditional channel decision. The call reads
files more than once: before/after receipts detect changes that persist, not an
atomic snapshot or a change followed by restoration. These checks neither
verify the source model nor establish observed individual transitions.

The explicitly chosen input and output axes are `tree_assigned` and `non_tree`.
The latter combines shrubs, non-cereal herbs and cereals; these are the
consumer's operational categories. Each pair is reclosed as exact rational
numbers from its represented grouped binary64 values. The question therefore
concerns this binary model and these exact represented margins. It does not
decide whether an unrestricted five-category common channel exists. Inferring
that a five-category channel induces one common binary channel requires a
separate lumpability assumption, which this account does not verify.

For input first-category fraction `p`, output fraction `q`, and shared channel
rows `a` and `b`, the model requires `q = p*a + (1-p)*b`, with `a,b` in
`[0,1]`. Rank two yields at most one pair, and rank one yields the exact
feasible endpoint witnesses of the remaining interval, or a single witness
when that interval collapses. Infeasibility is accompanied by source-keyed
rational coefficients that either annihilate both input columns while producing
a nonzero output or select a channel endpoint outside `[0,1]`. This is a
general algebraic decision for any admitted nonempty panel of at most 64
identified rows; the finite source and synthetic controls exercise, rather
than formally verify, the Python implementation. Pairwise contraction alone is
not sufficient.

`robust_separation` accepts one caller-declared before and after total-variation
error bound per cell for the **binary** distributions. For fixed separator
coefficients `c`, any single stochastic channel obeys the residual bound
`sum(abs(c_i) * (before_error_i + after_error_i))`: its binary contraction
coefficient is at most one. A separator gap strictly above this bound rules out
all channels under that declared envelope; equality or a smaller gap is
inconclusive. This does not estimate uncertainty or provide a probability law.
For a supplied channel, `propagation_bound` gives the tighter output TV bound
`abs(a-b) * before_error`. Error declarations, common channel, the axes,
source accuracy and temporal interpretation are assumptions, not observations.
