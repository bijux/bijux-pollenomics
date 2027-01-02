# Availability and observed zero

In a declared finite model, retain four reporting states: measured positive,
measured zero, not measured and unavailable. A measured zero is a result of
the measurement process; it can coexist with latent presence under imperfect
detection. The latter two states have no observed detection result and must
not be entered as measured zeros.

As a synthetic informative-selection control, assign probability 1/4 to each
of: true presence with measured positive, true absence with measured zero,
true absence with not-measured status, and true presence with an unavailable
record. All unavailable records in this model have latent presence, while
the measured zero has latent absence. Thus availability can be informative
about presence under a specified joint law, but the latent truth of a missing
record is not observed. The checker preserves the four masses separately and
returns an unresolved conditional probability when no unavailable record has
positive probability.

This addresses a finite reporting-status obligation in #2119. It does not
identify an actual Swedish reporting protocol, prove informative selection in
the archive, or establish vegetation absence or cultivation from counts.
