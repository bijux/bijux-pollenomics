# Episodic deposition and finite slice design

A finite experiment supplies a probability distribution over complete
nonnegative deposition vectors on declared time bins, a nonnegative matrix of
mixing and slice weights, and a selected finite subset of slice rows. The
checker pushes each joint temporal state through that operator, retaining the
complete joint observation law. It compares laws by exact total variation,
not by their means. A two-hypothesis equal-prior decision has minimum average
error `(1−TV)/2` for the specified laws; this does not validate the model.

In a one-bin synthetic example, a continuous unit-intensity state gives count
1, while an episodic family gives 0 or 2 with equal probabilities. Both have
mean 1 but their observation distributions are disjoint. A second scenario
family with exactly the same complete law as the burst family has TV zero,
even if its mechanism is labeled differently. Neither means nor labels alone
identify a biological deposition process.

For the design control, a no-event state has two zero time bins; an event in
either bin has amplitude 2 with probability 1/2 and is absent with probability
1/2. Slice 0 reads only the early bin and misses the late event. Two other
candidate slices each average both bins with weights 1/2. Exhaustive
enumeration of every one-slice design gives worst-case TV 1/2 for those two
tied designs and zero for the individual-bin slices. An over-budget design is
refused; enumeration is capped and an over-limit design remains unresolved.
The uncertainty alternatives are entire event-time laws, not independent
per-slice redraws. Actual sediment mixing, depth–age relationships, event
amplitudes and counting noise require independent source qualification. A
single observed pollen peak is not proof of an ecological event.
