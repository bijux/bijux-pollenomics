# Swedish persistence bin admission

The maintained persistence comparison validates every supplied target bin
before scoring any pair. A present bin must have the complete declared taxon
axis, nonnegative integer counts and a matching integer denominator. A null or
malformed present bin refuses the comparison even when its adjacent bin is
missing; it is not classified as missing evidence. Validated counts are copied
for the subsequent comparison.

Each returned record now includes `target_observation_status` and
`older_observation_status` as `missing`, `zero_total` or `positive_total`.
The existing comparison status still reports the missing side first, followed
by zero totals, incomplete spatial support or a matched comparison. The
additional fields expose a zero-total bin even when the other side is missing.
They are an additive change to an unversioned result and exact-shape consumers
need to accept them.

This admission check does not authenticate the source, validate the physical
site or chronology, or show that borrowed inputs were captured atomically while
a caller was modifying them. Matching and scores remain conditional on
the represented site, taxon and bin identities.
