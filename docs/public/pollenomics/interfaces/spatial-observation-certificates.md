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

## Synthetic support schematics

The diagrams identify the finite examples below. Their shapes are schematic and
do not represent a geographical map.

```mermaid
flowchart LR
  subgraph G[Connectivity support]
    GA[A] --- GB[B] --- GC[C]
  end
  subgraph T[Weighted tiles]
    TA[Tile A: area 2] --- TB[Tile B: area 1]
  end
  subgraph R[Regional flow]
    RA[A] --> RB[B]
    RC[C] --> RB
  end
  subgraph P[Endpoint-compatible paths]
    PA[A] --> PB[B] --> PD[D]
    PA --> PC[C] --> PD
  end
  subgraph L[Sampled lake clusters]
    LA[Cluster A] --- LA1[Lake 1]
    LA --- LA2[Lake 2]
    LB[Cluster B] --- LB1[Lake 3]
  end
```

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
as well as refusal when a positive denominator is not guaranteed. The exact
error budget is:

| Synthetic perturbation | Actual mean error | Conservative bound |
| --- | ---: | ---: |
| unchanged | 0 | 0 |
| value only | 1/15 | 1/15 |
| area only | 1/42 | 2/15 |
| area and value | 1/21 | 7/30 |

Tile identity,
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
and the national total stays 6. The synthetic support diagram is `A → B ← C`;
the flow witness transfers 3 into B. A national
decline such as `(2,1)→(1,1)` has unequal totals and is refused by the balanced
model; it needs an explicit removal sink, not invented transfer. The companion
`transfer_with_removal` adds that sink: `(4,1)→(1,3)` moves two units to the
second region and removes one, attaining the two-unit deficit lower bound.
Net increases are refused until a creation source is specified. Within-region
turnover, crop identity and actual parcel paths are not identified. Qualified
Swedish regional masks, temporal support and area units remain necessary.

## Lake weighting and core placement

For a bathymetry-dependent nonnegative weight `w(h,x)` and integrable
synthetic deposition `D(x)∈[0,1]`, the weighted lake functional is
`∫wD / ∫w`, defined only for positive total weight. On a finite common grid,
the preceding area/value bound applies with `aᵢ` equal to integrated nonnegative
weights. A jointly constrained family can be evaluated together; the bound
also covers all its members if each satisfies its declared weight and deposition
error bounds. Uniform weights recover the arithmetic mean for equal-area cells.
A denominator that can approach zero has no finite bound from this argument.

For finite core candidates and a shared finite scenario axis, the expected
squared error in a scenario is `bias²+variance` when bias and variance are
specified for the same estimand. The exact enumerator compares every
candidate's worst scenario and retains ties. In a synthetic example, A has
biases `(0,1/2)` and B `(1/4,1/4)`, both with variance `1/10`; their worst
risks are `7/20` and `13/80`, so B is the global finite minimizer. This does not
establish a continuous-lake optimum, bathymetry, focusing model, access or
sediment suitability. Those require qualified physical inputs and lake/core
identity.

## Endpoint-compatible paths

A finite time-expanded model conserves one positive cover mass from an initial
node to a final node along one directed path. Edge durations are positive,
capacities constrain that mass, and source and removal terms are explicitly
zero. The finite deadline bounds route length, so the feasible set is finite
and a minimum exists whenever it is nonempty. The enumerator refuses more than
100,000 total expanded states or simultaneously pending/completed routes
rather than returning a partial optimum.
The model excludes split flows and within-node changes; an optimum therefore
applies only to these encoded constraints.

In the synthetic network `A→B→D` and `A→C→D`, both routes use two time units
and carry the same mass between the same endpoints. Their total `(travel,
disturbance)` costs are `(1,4)` and `(4,1)`. Travel-only weighting selects B;
disturbance-only weighting selects C; equal weighting ties them. Deadline one
or capacity below the required mass makes both infeasible. The two path
witnesses demonstrate that endpoints do not determine intermediate routes.
Qualified Swedish temporal maps, movement restrictions and physical meaning of
costs are missing; mathematical cover transfer is not observed migration.

## Finite front identifiability

For one declared epoch, a synthetic front at latitude t defines cell cover
`baseline + amplitude·1[latitude≤t]`, with nonnegative amplitude and cover in
`[0,1]`. Each finite receiver is a nonnegative unit-weight average of those
cells. A model state includes front, baseline and amplitude; alternative
positions may use any nuisance state in the declared finite family. For
componentwise error bounded by ε, two prediction vectors are compatible with
one observation exactly when every coordinate differs by at most `2ε`.
Enumerating every distinct-front pair therefore gives a complete ambiguity
certificate for this finite family. A displacement is uniformly detectable only
if every admitted pair at or above that displacement is outside these overlapping
error boxes; report a failed certificate when no such nonvacuous pair exists. The exact
`minimum_detectable_displacement` searches the observed distinct finite
displacements, includes equality at the threshold, and returns no threshold
when the largest possible displacement remains ambiguous.

On synthetic latitudes 0, 1, 2 with baseline 0 and amplitude 1/2, identity
receivers distinguish fronts 0 and 1 without error. A receiver restricted to
latitude 0 cannot. A zero-amplitude model with baseline 1/2 gives the same
single-receiver observation as the first front, showing nuisance confounding;
ε=1/4 also makes the two identity-receiver error boxes touch. This model assumes
one front and one epoch; multiple introductions are outside the family and
must not be forced into its certificate. Qualified Swedish geometry, chronology,
receiver support and amplitude assumptions are missing.

## Finite packing and reconstruction error

Let M≥2 equiprobable admissible landscapes be pairwise separated by at least
`2δ` in the declared metric. Decode an estimate to a nearest landscape. If its
estimation error is strictly below δ, the correct state is the unique nearest
one. Thus `P(error≥δ) ≥ P(decoding error)`. Fano's inequality in bits gives
`P(decoding error) ≥ max(0, [H(Θ|Y)−1]/log₂M)`. To see the bound, let E
indicate decoding error. Given Y and E=0, Θ is known; given Y and E=1, at most
M−1 states remain. The entropy chain rule therefore gives
`H(Θ|Y) ≤ H(E|Y)+P(E=1)log₂(M−1) ≤ 1+P(E=1)log₂M`.
Rearranging gives the displayed bound. The bound can be vacuous; it neither
identifies the true landscape nor certifies a physical model.

For four synthetic one-cell covers `(0,1/3,2/3,1)` with δ=1/6, a constant
observation has `H(Θ|Y)=2` bits and yields lower bound 1/2. An observation
revealing which pair contains the state leaves one bit and gives the vacuous
bound zero; unique labels also give zero. All prior state probabilities are
1/4. The deterministic finite implementation computes conditional entropy
exactly when observation-fiber sizes are powers of two and refuses unsupported
fiber sizes, M≤1, nonphysical cover and insufficient separation. The constant
case's exact optimal index error is 3/4, which independently exceeds the lower
bound. Swedish receiver kernels, landscape support and noise are not qualified.

## Height selection for a finite source contrast

A synthetic finite feasible family consists of source vectors `x∈[0,1]^n` and
positive calibration `g` shared across all heights. A height h supplies a
nonnegative response vector `k_h` and prediction `g k_hᵀx`. Errors are allowed
independently within `±ε` for each height. A selected height subset identifies
a specified linear contrast on this family exactly when every pair of states
with distinct contrast has disjoint error boxes at at least one selected height.
The implementation exhausts subsets of at most twelve heights in increasing
cardinality, returning all minimal subsets or refusing an unsupported contrast.
This is a finite family result, not a continuous-source or statistical-coverage
theorem.

For source states `(1,0)` and `(0,1)`, common responses `(1,1)` and `(2,2)`
are proportional and do not distinguish the first-source contrast; response
`(1,0)` does, so that single height is the finite optimum. The states
`x=(1/2,0), g=2` and `x=(1,0), g=1` remain indistinguishable under every linear
height response although the unscaled source differs. More heights cannot
resolve this shared-calibration ambiguity. A search of the maintained Pollenomics and LRA Python/Rust source found no
matching multi-height pollen consumer beyond this finite certificate. Physical
multi-height transport, measurement dependence, noise and source-qualified
observations are not established.

## Clustered lake sampling and variance

For a finite population with a declared distribution over sampled subsets,
let `πᵢ` be each unit's inclusion probability and `T̂=Σsample yᵢ/πᵢ` the
Horvitz–Thompson total. With every πᵢ>0, `E_design T̂=Σyᵢ` and its exact
variance is `Σsample P(sample)(T̂−Σyᵢ)²`; selection probabilities and lake
identity are part of the design. In a synthetic two-cluster design, sample
cluster A with values `(1,3)` or cluster B with value `(2)`, each with
probability 1/2. The second stage takes every lake in the chosen cluster.
All π are 1/2, total is 6, estimates are 8 and 4, and design variance is 4. Zero inclusion is refused.

Separately, for fixed weights and a nested model `errorᵢ=unitᵢ+cluster_c+regional`
with independent components, diagonal variance σ², same-cluster covariance ρ and
between-cluster covariance τ with `0≤τ≤ρ≤σ²`, the model variance is
`(σ²−ρ)Σwᵢ²+(ρ−τ)Σc(Σi∈c wᵢ)²+τ(Σwᵢ)²`. These are conditional model
components, not design-based inclusion probabilities. For three equal weights,
clusters `(A,A,B)`, `(σ²,ρ,τ)=(1,1/2,1/4)`, contributions are
`(1/6,5/36,1/4)` and total `5/9`, versus independent-lake `1/3`.
For four equal weights in two equal clusters and τ=0, this reduces to the usual
`[1+(m−1)ρ/σ²]σ²/n`. Negative dependence can instead make the independent
formula too large: two equal weights with variances 1 and covariance −1/2 have
variance 1/4 rather than 1/2. That control is outside the nonnegative nested
component model. The synthetic support is `cluster A: lake 1, lake 2; cluster B: lake 3`.
Qualified Swedish inclusion probabilities, independent physical lake identities
and spatial covariance are not established.
