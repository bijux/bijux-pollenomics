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
