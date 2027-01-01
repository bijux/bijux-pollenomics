# Compatibility of a shared regional background

In this synthetic scalar diagnostic, every distinct receiver i admits one
closed interval [lᵢ,uᵢ] for a shared regional cover fraction b∈[0,1]. A common
background exists exactly when maxᵢ lᵢ≤minᵢ uᵢ; the common feasible interval
is that intersection, including its endpoints. If the intersection is empty,
the joint model is incompatible and no sign bound is returned. Duplicate
receiver identities are refused rather than counted as independent evidence.

For receiver A with [1/4,3/4] and B with [2/5,3/5], the shared interval is
[2/5,3/5]. For an independently declared local fraction 1/2, local minus
regional cover has attained range [−1/10,1/10], so its sign is unresolved.
A point constraint at 2/5 gives +1/10; another receiver interval [4/5,1]
conflicts with A and admits no shared background. The intervals and local
fraction are modeled constraints, not empirical estimates or probability
intervals. The general nonlinear LOVE handoff cannot be replaced by this
scalar interval calculation.

This advances the common-background compatibility and sign-sensitivity
questions in #2151. Source-qualified regional runs, physical receiver
identity, period, axis, units, donor eligibility and the actual local model
are still required for Swedish output; no current regional fit is asserted.

For a specified reference background b₀, `minimum_displacement` projects b₀
onto the common closed interval. The projection is itself feasible, and any
other feasible b is at least as distant on the real line, so its returned
absolute displacement is both a lower bound and attained optimum. With the
common interval [2/5,3/5], b₀=1/2 has zero displacement and b₀=1/5 has
minimum displacement 1/5, attained at 2/5. An empty intersection returns a
conflict, not a finite displacement. This is a scalar synthetic model; it does
not qualify an actual shared-PPE vector or a nonlinear LOVE observation.
