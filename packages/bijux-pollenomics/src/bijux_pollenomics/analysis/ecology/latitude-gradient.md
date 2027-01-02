# Conditional latitude-gradient identification

This is a synthetic two-receiver calculation, not a Swedish estimate or an
independently qualified pollen-productivity estimate. Its identity is
`synthetic-two-receiver-shared-scale`; south and north are two distinct receiver
supports with normalized latitude scores −1 and +1, respectively. The result
is a contrast between those declared receiver values, not a continuous spatial
field or a pointwise map. The observation unit is a dimensionless response and
the state is a fraction; the positive calibration scale maps cover to response.
A physical application needs source-owned receiver footprints, time windows,
taxa, laboratory errors, a joint calibration law and geographic support.

Let Cᵢ=α+βgᵢ+uᵢ, where the intercept α is unrestricted, each nuisance value
lies in [−h,h], Cᵢ∈[0,1], and the declared nonnegative response yᵢ is within e
of sCᵢ. The same positive s is
used at both receivers; it is chosen from a declared finite nonempty family.
This deterministic common-scale dependence is not a confidence distribution.
For each s, intersect [(yᵢ−e)/s,(yᵢ+e)/s] with [0,1]. If either intersection
is empty, that scenario is infeasible. If both are nonempty, independent
endpoint choices and uₛ,uₙ∈[−h,h] give the sharp interval
`[(Cₙ,low−Cₛ,high)/2−h, (Cₙ,high−Cₛ,low)/2+h]`. At each endpoint set the
covers to their indicated bounds, set nuisance values to the corresponding
opposite extremes and choose α=(Cₛ+Cₙ−uₛ−uₙ)/2. These are attaining witnesses,
not numerical optimizer output. The returned per-scale intervals retain any
gaps in their union; their outer extrema classify the sign only when every
admitted interval is strictly positive or strictly negative. Equality or a
mixture of signs is `crosses_zero`. An empty family is invalid, and a family
with no physically feasible scale is `infeasible` rather than evidence of a
positive or negative gradient. Arithmetic is exact rational arithmetic.

With (yₛ,yₙ)=(1/4,3/4), h=e=0 and one common scale from {1,4}, the only
possible β values are 1/4 and 1/16, both positive. Permitting independent
scales chosen from the same marginal set allows sₛ=1 and sₙ=4, giving
(Cₛ,Cₙ)=(1/4,3/16) and β=−1/32. This altered family demonstrates the role of
the shared assumption; neither independence nor sharing is established for a
real calibration. For s=1 and h=1/16 the sharp interval is [3/16,5/16]. With
h=3/8 it is [−1/8,5/8]: β=−1/8, α=1/2 and
(uₛ,uₙ)=(−3/8,3/8) attain the negative endpoint while reproducing both
observations. The positive endpoint is attained by β=5/8 and nuisance
(+3/8,−3/8). The [support illustration](latitude-gradient-support.svg) and
[sensitivity illustration](latitude-gradient-sensitivity.svg) depict these
exact declared controls; coordinates are diagrammatic, not geographic.

A positive β under this constrained finite family does not establish its cause,
a national trend, or an integrated lake response. Larger nuisance families,
other receiver operators or correlated errors require their own joint model.
Coordinate real support and sensitivity with #2611, #2636 and #2670.
