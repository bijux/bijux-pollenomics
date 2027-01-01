# One-sided window reassignment and composition

Let U be a nonnegative retained count vector on a fixed taxon panel, B=ΣU>0,
and V a nonnegative arriving vector with C=ΣV. If C>0, put u=U/B and v=V/C.
The new composition is `(B/(B+C))u + (C/(B+C))v`; therefore
`TV(u,(U+V)/(B+C)) = C/(B+C) TV(u,v) ≤ C/(B+C)`. The inequality is attained
when u and v have disjoint supports, while identical u and v give zero change.
When C=0 the distance and bound are both zero. A zero retained total makes the
original composition undefined and is refused; it is not an observed zero.

For U=(10,0), V=(0,5), the exact change and bound are both 1/3. For
U=(10,0), V=(5,0), the change is zero despite the same bound. `reassignment`
checks aligned nonnegative integer counts and returns exact fractions. The
bound is for arrivals only, not a claimed exact result for simultaneous arrivals
and departures. It advances the window-boundary question in #2139 without a
probability interpretation. Admitted Swedish sample identities, taxon panels,
chronology assignments and denominator conventions remain necessary before an
empirical sensitivity can be computed.
