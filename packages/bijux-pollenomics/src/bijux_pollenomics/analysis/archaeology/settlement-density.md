# Settlement-density identification under visibility and preservation

This is a synthetic, single-window calculation. It does not use Swedish site
counts, establish a sampling frame, count people from features, or establish
that any historical settlement was occupied. A source-qualified population
inference needs the site identity, time window, survey and recording process,
visibility, active occupancy and settlement-size information for the same
population. Recorded archaeology can combine persistent, reused or overlapping
sites and is not automatically an active-site intensity.

Let λ be the density of candidate settlement locations per km² in one named
window, v their mean probability of recording, o the active fraction, and h
the mean people per active settlement. In this model the recorded-location
intensity is `R=λv` and the population density is `D=λoh` people/km².
For a separate illustrative feature observation assume one potential feature
per person, retention probability p and common survey visibility; then its
expected recorded feature intensity is `F=λvohp`. These are model expectations,
not claims that archaeological features are people or that individual records
are independent. Counts from another window or changing support cannot be
substituted into these equations without an explicit overlap model.

The two retained states below have the same `R=1` and `F=1` per km², but
different populations. Their full joint assumptions, rather than independently
combined marginal intervals, define the admissible family:

| State | λ | v | o | h | p | D (people/km²) |
|---|---:|---:|---:|---:|---:|---:|
| A | 2 | 1/2 | 1/2 | 4 | 1/2 | 4 |
| B | 4 | 1/4 | 1/2 | 8 | 1/4 | 16 |

Thus the exact identified set over these two states is `{4,16}` and its attained
interval hull is `[4,16]`; it is not a bound over all possible populations.
If independently qualified measurements establish both `v=1/2` and `p=1/2`,
only A remains in this family and the hull narrows to `[4,4]`. Separately,
if active site intensity `λvo` is known and positive, the observed ratio
`F/(λvo)` identifies only the product `hp`. An independent strictly positive p measurement
then identifies h in this model. At p=0 the product is zero for every h, so
preservation calibration alone does not identify settlement size. Without that measurement `(h,p)=(4,1/2)`
and `(8,1/4)` both yield product 2. Without occupancy or active-site
information even that ratio is not identified. When visibility is zero,
`R=F=0` regardless of λ and h; finite bounds then depend entirely on the
explicit family. Empty compatibility is refused, not converted to zero density.

The [sensitivity figure](settlement-density.svg) depicts these finite states,
not uncertainty intervals estimated from observations. The executable model
filters only jointly feasible states and preserves window identity. No matched,
qualified combination of Swedish settlement counts, per-unit land demand and
catchment overlap is supplied here, so a HYDE feasibility comparison or land
requirement is not inferred. See #2749, #2750 and #2702 for the respective
observation, occupation and source-support questions.

## Source and support ledger

| Identity | Observation and support | Status |
|---|---|---|
| A and B | Synthetic expected site and feature intensities per km² in one common named window | Exact controls; no individual sites or historical ages are asserted |
| Zero-visibility control | Synthetic finite family on the same window and area units | No observed locations or features; population remains unresolved |
| Swedish archaeological evidence | Physical-site identities, survey inclusion, dates, active occupancy and settlement-size measurements | Not qualified by these controls; no national population conclusion |
| Land-use scenario | Matched per-settlement requirements and overlap/catchment constraints | Not supplied; no HYDE feasibility comparison |
