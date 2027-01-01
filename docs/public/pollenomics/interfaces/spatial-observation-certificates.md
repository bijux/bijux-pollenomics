---
title: Spatial observation certificates
audience: reader
type: guide
status: canonical
owner: bijux-pollenomics-docs
last_reviewed: 2027-01-01
---

# Spatial observation certificates

All examples in this guide are synthetic. They are conditional mathematical
controls, not source-qualified Swedish observations or historical conclusions.

## Point-sampling gaps

On a compact metric domain with a nonempty finite point-sample set S, the
continuous distance function `d(x,S)` attains its maximum fill distance h.
The fields `f₀(x)=0` and `f₁(x)=min(1,L d(x,S))` lie in `[0,1]`, are
L-Lipschitz and agree on S. At a target x their separation is
`min(1,L d(x,S))`; any estimate based only on the shared sample values has
worst-case pointwise error at least half that separation. At a maximizer the
bound is `min(1,Lh)/2`. The saturation, L=0 and complete-sampling cases are
included. This is not a national area-average lower bound.

For a synthetic one-dimensional grid 0–4 sampled at endpoints and L=1/4,
the witness values are `(0,1/4,1/2,1/4,0)`. At x=2 the bound is 1/4.
The tests independently check every pairwise Lipschitz inequality. Real pollen
receivers integrate spatial response; they do not automatically reveal point
values. An actual-operator bound would need two admissible fields with equal or
statistically indistinguishable receiver outputs. Swedish land support, sampling
locations, a defensible L and receiver properties are not established here.

## Connectivity depends on the joint field

Consider the synthetic three-cell land graph `A — B — C`, with named regions
A and C. A cell is active only when its change is strictly greater than zero;
equality is inactive. The event is a path of active cells from A to C. The
exact finite law is a probability on complete joint field states, not a product
of cell marginals.

| Joint law | States, each probability 1/2 | Each cell's positive probability | Connection probability |
| --- | --- | ---: | ---: |
| Shared | `000`, `111` | 1/2 | 1/2 |
| Alternating | `101`, `010` | 1/2 | 0 |

The synthetic coverage figure above is the complete three-cell graph, not a
Swedish land mask. Tests also check a deterministic active path, a disconnected
graph and equality to the threshold. Independence would be an additional
assumption, not a consequence of marginal probabilities. No source-qualified
joint field, Swedish mask or historical corridor is asserted here.

## Area-weighted tile error

For disjoint tiles on one declared common physical support, let original areas
`aᵢ≥0`, cover `0≤vᵢ≤1`, `A=Σaᵢ>0`, and mean `m=Σaᵢvᵢ/A`. Suppose
simplification changes area and value by at most `δaᵢ` and `δvᵢ`, and
`Bmin=A−Σδaᵢ>0`. Both denominators are then positive. Without assuming errors
are independent, the triangle inequality gives

`|m'−m| ≤ [Σ(aᵢδvᵢ+δaᵢ|vᵢ|+δaᵢδvᵢ) + |m|Σδaᵢ] / Bmin`.

This conservative bound need not be sharp, and it accounts only for declared
simplification errors, not reconstruction uncertainty or unmodeled overlap.
Synthetic support is two disjoint tiles A and B with areas 2 and 1, cover 1/4
and 3/4. The tests check unchanged, value-only, area-only and joint changes,
as well as refusal when a positive denominator is not guaranteed. Tile identity,
land mask, area units and simplification errors must be qualified before this
formula is applied to a Swedish atlas.

## Regional redistribution and national total

For finite disjoint regions with nonnegative areas and equal national totals,
allow movement between every pair of regions and retain as much as possible
within each region. The minimum transferred area is the sum of regional
decreases, equivalently the sum of increases. Every feasible flow must export
at least each decrease; the greedy surplus-to-deficit flow attains this lower
bound. The certificate applies to this complete-graph accounting model, not to
restricted routes or observed physical parcel movement.

A synthetic regional bridge has `(A,B,C)` areas `(3,1,2)` before and `(1,4,1)`
after, in common area units: A and C decrease by 2 and 1, B increases by 3,
and the national total stays 6. The flow witness transfers 3 into B. A national
decline such as `(2,1)→(1,1)` has unequal totals and is refused by the balanced
model; it needs an explicit removal sink, not invented transfer. Within-region
turnover, crop identity and actual parcel paths are not identified. Qualified
Swedish regional masks, temporal support and area units remain necessary.
