# Core uncertainty and basin candidates on a line

For a declared closed core-coordinate interval [u,v] and closed basin interval
[p,q] on one synthetic length axis, the minimum possible distance is
`max(0,p−v,u−q)`; the maximum is attained at an uncertainty endpoint because
point-to-interval distance is convex. The two endpoint distances are
`max(0,p−u,u−q)` and `max(0,p−v,v−q)`. Thus intersection is equivalent to
minimum distance zero. A basin is necessarily closer than another only when
its maximum distance is strictly below the other's minimum; tied bounds do not
establish dominance.

For uncertainty [0,2], basin A=[0,1/2] and B=[3/2,2] both intersect, so
both remain candidates. A point estimate at 1/4 has distance zero to A and
5/4 to B, but choosing only the nearest point would hide B's feasible location.
Each basin has distance range [0,3/2] on the complete uncertainty interval.
The implementation returns unique-in-frame or no-match-in-frame only when the
caller declares the basin frame exhaustive; otherwise it reports unresolved,
even with one listed candidate. No-match in a supplied frame is not proof of
absence of a historical lake. Names, reported areas and catchment evidence
are distinct necessary conditions and are not invented here.

This bounded synthetic control advances the interval and false-uniqueness
questions in #2148. Actual two-dimensional coordinate uncertainty, polygon
geometry, historical basin identity, source rights and propagation into
REVEALS/LOVE remain unqualified.
