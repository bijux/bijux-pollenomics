# Relative productivity on a plot–taxon overlap graph

In a synthetic calibration design, taxon i has positive productivity ρᵢ,
plot j has known nonnegative coefficient aⱼᵢ equal to vegetation multiplied
by its receiver response, and pⱼᵢ=aⱼᵢρᵢ / Σₖ aⱼₖρₖ. Each plot denominator is
positive. Conditional on a fixed positive count total, the taxon counts follow
a multinomial law with this probability vector; inference of the distribution
from finite realized counts has uncertainty and is not an exact ratio estimate.
A zero coefficient can represent absent cover or zero receiver response; a
reported zero count alone is neither.

Connect taxa when two have positive coefficients in a common plot. For each
edge, `(pⱼᵢ/aⱼᵢ)/(pⱼₖ/aⱼₖ)=ρᵢ/ρₖ`; therefore paths identify all ratios
inside a connected component. Conversely, multiplying every productivity in a
component by an arbitrary positive component-specific scale preserves each
plot distribution, because no plot connects distinct components. Connectivity
is necessary and sufficient for a relative ratio to be identified from the
complete plot laws under the stated known-coefficient, positive-productivity
model. One component scale remains even in a connected design. A never
observed taxon is an isolated component. Contradictory cycles refuse a joint
positive vector rather than selecting a compromise.

`identify` constructs a spanning traversal and independently checks every
encountered edge against the derived ratios, which verifies exact consistency.
The tests compare a connected chain with a disconnected design, a zero-kernel
or zero-cover isolated taxon, and incompatible cycles. This certificate is
for synthetic probability laws; finite count sampling, detection, plot
vegetation and receiver uncertainty can invalidate the assumptions. Actual
qualified plot records, source identities, taxon crosswalks and receiver
calibration are required before application. This relates to #2174, #2607
and #2664 without establishing their empirical premises.
