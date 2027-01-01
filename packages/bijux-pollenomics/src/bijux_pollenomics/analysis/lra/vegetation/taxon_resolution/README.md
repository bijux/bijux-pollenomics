# Taxon resolution and ecological turnover

These are synthetic controls, not results for Swedish sites. Source-specific
concept mappings, shared pollen productivity calibrations and matched Swedish
samples have not been qualified. A recorded pollen taxon is not automatically
a plant functional type or a vegetation-cover fraction.

## Shannon entropy and observation resolution

For a finite fine-taxon universe, Shannon entropy is `−Σ pᵢ ln pᵢ`, with
`0 ln 0 = 0`. Each disjoint group has total `m`, `n` permitted fine taxa,
and a common per-taxon cap `u`, with `m ≤ nu`. The maximum is attained by
`m/n` in each position. The minimum fills positions to `u`, then puts any
remainder in one position: that vector majorizes every feasible allocation,
and Shannon entropy is Schur-concave. The implementation returns both exact
fractional witnesses; entropy values are floating-point evaluations, not
outward-rounded interval certificates. The upper bound requires finite `n`:
without such a bound, splitting a positive group among arbitrarily many
admissible taxa increases entropy without bound.

| Declared groups | Lower witness | Upper witness | Entropy range in nats |
| --- | --- | --- | --- |
| one taxon, mass 1 | (1) | (1) | 0 to 0 |
| two taxa, mass 1 | (1,0) | (1/2,1/2) | 0 to ln 2 |
| three taxa, mass 1/2, cap 1/3; one taxon mass 1/2 | (1/3,1/6,0,1/2) | (1/6,1/6,1/6,1/2) | H(lower) to ln 2 + (ln 3)/2 |

A fixed latent state `(1/2,1/2)` reports entropy `ln 2` when its two taxa
are separate and zero when they are grouped. The coarse observation `(1)`
also admits latent `(1,0)`, so fine diversity is not identified. For two
sites of equal weight, one reported finely and the other coarsely, the mean
source-specific entropy is `ln 2 / 2`, whereas applying the same coarse
operator to both sites gives zero. Pooling or averaging these nonlinear
quantities must therefore name the weighting and operator. The
[resolution figure](resolution.svg) depicts these exact synthetic shares.
Coordinate future source crosswalk and support qualification with #2606,
#2631 and #2729; reporting resolution alone does not establish ecological
diversity or temporal change.

## Fine-scale turnover and source-specific groupings

For a declared finite joint family of candidate fine states, total variation
`D(p,q)=1/2 Σ |pᵢ−qᵢ|` on the explicitly crosswalked common universe is an
ecological composition distance, not raw pollen dissimilarity. The finite
search evaluates the *joint* family and returns attaining lower and upper
pairs; it does not form an independent Cartesian product. Shared PPE and taxonomy
parameters must be encoded in those pairs by the caller. Comparing with an
independently calibrated relaxation requires enumeration of the separately
specified relaxed family, not an assumption that such combinations occurred.
Every source concept must have an explicit crosswalk: unknown mappings are
refused. A taxon absent from a declared source universe has zero share in
that model, not proof of ecological absence. Counts must first be normalized
on a matched denominator and support.

| Synthetic pair | First report | Second report | Fine total variation |
| --- | --- | --- | --- |
| `(1,0)` and `(0,1)`, both grouped | `(1)` | `(1)` | 1 |
| `(1/2,1/2)` twice, fine then grouped | `(1/2,1/2)` | `(1)` | 0 |
| `(1/2,1/2)` and `(3/4,1/4)`, both fine | `(1/2,1/2)` | `(3/4,1/4)` | 1/4 |

The first two rows demonstrate hidden change and classification-only change;
the third exhibits a positive lower bound for its declared singleton joint
family. A positive bound rules out reclassification alone only within the
admitted model. Different source counts, uncertain cross-edition concepts,
shared calibration families and actual Swedish evidence require separate
qualification. See #2631 and #2753; group stability does not imply species
stability.

A shared-calibration synthetic control admits joint pairs `(a,b)` and `(b,a)`
for `a=(1,0)` and `b=(0,1)`; its minimum and maximum distance are both 1.
Independently pairing the same marginal alternatives additionally admits
`(a,a)` and `(b,b)`, reducing the relaxed minimum to 0. This comparison is
about the declared joint family; it does not qualify a calibration source.
