# Paired-material reservoir offsets

For a declared set of contemporaneous material comparisons, orient each edge
from material `u` to `v` and write its incidence row with -1 at `u` and +1 at
`v`. In the exact additive model, the observed difference is the row multiplied
by the vector of offsets. Traversing a spanning forest assigns one potential to
each material. A remaining edge must agree with the resulting path difference;
an inconsistent cycle rejects the exact model.

The kernel of the incidence matrix consists of vectors constant on each
connected component: every edge forces equality of the two endpoint entries,
and any componentwise constant vector satisfies every edge. Consequently an
offset contrast is identifiable if and only if its endpoints belong to the
same component. One additive gauge remains per component. A known common
reference can join components only when its relations to them are separately
qualified; it is not created from a shared name. A prior may instead regularize
an otherwise unidentified contrast, but its posterior is conditional on that
prior and is not an exact identification by the data.

The calculator propagates the declared *full* edge covariance along the chosen
path, `wᵀΣw`, including cross terms. It validates positive semidefiniteness
exactly but cannot qualify the origin of the covariance. Exact consistency of
edge values is required; noisy inconsistent cycles need a separate statistical
model and are refused, not silently repaired. The tests construct a three-node
synthetic network, disconnected components, an inconsistent cycle, correlated
edges and an external anchor. Graph connectivity does not demonstrate material
contemporaneity, calibration, a Swedish source, or finite-sample precision.
Qualified paired dates, sampling context and their joint calibration covariance
are required before applying this calculation to a real core.
