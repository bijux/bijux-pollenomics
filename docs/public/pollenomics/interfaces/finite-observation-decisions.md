---
title: Finite pollen observation and decision controls
audience: reader
type: guide
status: canonical
owner: bijux-pollenomics-docs
last_reviewed: 2027-01-01
---

# Finite pollen observation and decision controls

These examples use synthetic probabilities, not Swedish samples. Their conclusions
are conditional on the specified observation laws, state spaces, priors and losses.
Neither information ordering nor an observed zero establishes ecological absence,
physical suitability, cultivation or source accuracy.

## Parameter-independent grouping

For finite parameter states θ, fine observations X and coarse observations Y,
let K(y|x) be one stochastic channel independent of θ. A coarse decision rule
δ(a|y) induces the fine rule ∑ᵧ K(y|x)δ(a|y). Therefore every coarse rule has
exactly the same risk as an available fine rule. The minimum Bayes risk with X
cannot exceed that with Y for any proper prior and bounded loss; randomized rules
are included. Equality holds for a given prior and loss if an optimal fine rule
can be represented by such a composed coarse rule. In finite spaces an optimal
deterministic rule exists because each observation's risk is linear in the
randomized action probabilities.

The exact synthetic test groups the first two of three observed taxa. Its fine
rows are `(1/2, 1/2, 0)` and `(0, 1/2, 1/2)`; the common grouping channel
produces `(1, 0)` and `(1/2, 1/2)`. Equal prior and 0–1 loss give risk 1/4 for
both experiments. The code validates every channel row and checks all
deterministic rules independently. A state-dependent channel is not admitted as
one common garbling: it could create information about the state. A separate
four-state example observes either the first or the second bit; each experiment
has lower risk for its own bit, so neither dominates for every decision. Real
taxon merging requires authenticated concepts and a common observation process.
