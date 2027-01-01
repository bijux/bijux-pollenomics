# Excluded-taxon ambiguity on a simplex face

This synthetic diagnostic has full cover c=(c₁,c₂,c₃) in the unit simplex
and observed linear response F(c)=(c₁+c₃,c₂). The third taxon has the same
response column as the first; it is not independently resolved by this
observation. For an exact closed response `(p,1−p)`, all feasible states are
`(t,1−p,p−t)` with 0≤t≤p. Thus c₁+c₃=p is invariant but the named cereal
contrast c₁ ranges sharply from 0 to p. Both endpoints are attained. At p=1/2,
`(0,1/2,1/2)` and `(1/2,1/2,0)` give the same observation and differ by
1/2 in c₁. A closed partial panel must not be relabeled as a complete
vegetation composition.

The full linear kernel is spanned by (1,0,−1), but at p=0 the only feasible
state is `(0,1,0)`: neither nonzero direction along that kernel stays inside
the simplex. In general, uniqueness at c* is equivalent to the absence of a
nonzero feasible difference c−c* in the kernel. This is stronger than requiring
the unrestricted kernel to vanish. An identity three-taxon response is an
interior full-rank control. `endpoints` computes the complete exact fiber's
extremal witnesses and refuses invalid observed mass.

The example advances the fitted-panel and active-boundary questions in #2180;
it is not a Swedish regional reconstruction. Native taxon membership,
source-compatible response ranges, excluded observation mass, overlap and
source-qualified regional runs remain necessary for empirical bounds.
