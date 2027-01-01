# A finite cover fiber with bounded model discrepancy

Take a synthetic national frame of two fixed, equal-area cells, with covers
`x₁,x₂∈[0,1]`, and target `Q=(x₁+x₂)/2`. One exact observation has the
operator `y=x₁+d`, with `|d|≤b`; the additional observation-noise bound is
zero. Thus the joint fiber retains the constraint linking cover and model
discrepancy. For a supplied observation `y∈[0,1]`, the sharp point bounds
are `x₁∈[max(0,y−b),min(1,y+b)]` and `x₂∈[0,1]`; using their compatible
endpoint witnesses gives the sharp national bounds
`[max(0,y−b)/2,(min(1,y+b)+1)/2]`. Missing observations are unavailable,
not zero. This is a deterministic uncertainty family, not a confidence set.

| Synthetic support | `b=0` | `b=1/4` | `b=1/2` |
| --- | --- | --- | --- |
| observed cell, `y=1/2` | `[1/2,1/2]` | `[1/4,3/4]` | `[0,1]` |
| unsampled cell | `[0,1]` | `[0,1]` | `[0,1]` |
| equal-area national mean | `[1/4,3/4]` | `[1/8,7/8]` | `[0,1]` |

At `b=1/4`, `(x₁,x₂,d)=(1/4,0,1/4)` and `(3/4,1,−1/4)` attain
the respective bounds and the same observed value. At `b=1/2`, fields
`(0,0)` with `d=1/2` and `(1,1)` with `d=−1/2` are indistinguishable while
the national target ranges over its entire physical domain. Zero assumed
discrepancy does not prove the real forward model is adequate.

A separate regularity control observes both cells at `1/2` and imposes the
joint restriction `d₁+d₂=0`, with `|dᵢ|≤1/2`. Both individual covers can
range over `[0,1]`, yet their mean is exactly `1/2`. Dropping the joint
restriction permits both national means 0 and 1. This is a stated algebraic
constraint, not a measured spatial correlation.

## Exact primal and dual

For the one-receiver model, the lower-bound linear program is
`min (x₁+x₂)/2` subject to `x∈[0,1]²`, `d∈[−b,b]` and `x₁+d=y`.
Using unrestricted multiplier `λ` for `y−x₁−d=0`, minimizing the
Lagrangian over those closed box domains gives the dual lower function
`g(λ)=λy+min(0,1/2−λ)−b|λ|`. Every multiplier is dual feasible and weak
 duality gives `g(λ)≤Q`. For `y=1/2,b=1/4`, `λ=1/2` gives `1/8`,
equal to the exhibited primal witness. The upper bound follows by the same
argument on complementary covers `1−x` and observation `1−y`. The feasible
box is nonempty, closed and compact, the objective is continuous, and finite
linear-program duality applies; `x₁=x₂=1/2,d=0` gives a relative-interior
feasible point for the illustrated positive-bound case. The zero-bound case
uses the relative interior of the singleton discrepancy set. These conditions
refer only to this represented convex finite model.

## Joint change

For two periods, the executable finite history roster carries both cover
fields and both discrepancies together and matches the two observations
before optimizing `ΔQ`; it does not mix old and new components of different
histories. For equal observations `1/2`, the stated family includes a
`(0,0)→(1,1)` cover history with discrepancy `1/2→−1/2`, a reverse history,
and a stable half-cover history. With bound `1/2`, the exact range is
`[-1,1]` with both sign witnesses. Restricting the bound to zero retains only
the stable history, giving zero in this finite family. A separate finite
zero-discrepancy family with observations `1/4→3/4` has changes
`[1/4,3/4]`, providing a conditional robust-positive control. An empty fiber
is unavailable, not a sign certificate.

No supported Swedish network, validated discrepancy class, spatial weights,
uncertainty probability or source-qualified observation is established here.
Pollen-weighted lake responses cannot simply be substituted for point cover.
These examples do not establish a national cereal trend. See #2617 and #2670.
