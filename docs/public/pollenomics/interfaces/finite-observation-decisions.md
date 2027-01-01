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

## Fixed decision risk under count-law misspecification

The declared neighborhood here constrains the **data-generating count law at a
fixed truth**, not a posterior or an unspecified joint model. Let a fixed rule
have losses in `[0, L]`. For distributions P and Q on the same finite count
axis, `|E_Q loss − E_P loss| ≤ L TV(P,Q)`, where `TV` is half the L1 difference.
This follows by separating positive and negative probability differences; it
does not justify applying a posterior bound to a misspecified likelihood.

For a fitted binomial `n=2, p=1/2`, the count law is `(1/4, 1/2, 1/4)`.
With equal prior on `p=1/2` and `p=3/4`, and unit misclassification loss,
the Bayes rule selects `p=3/4` only for count two. At truth `p=1/2` its
fixed-rule risk is `1/4`. Synthetic alternatives `(3/8, 1/4, 3/8)` and `(1/2, 0, 1/2)`
have total variation `1/4` and `1/2` respectively. At radius `1/4` the first
is admitted with risk `3/8`; the second is excluded. Exhaustive enumeration of
this declared finite family gives `3/8`, and the general bound gives `1/2`.
The radius is illustrative, not estimated from independent pollen replicates.
A prior may define how the fixed rule was selected, but this calculation is a
fixed-truth frequentist risk, not its posterior expected loss. Source count laws,
replication, model choice and a scientifically justified uncertainty class remain
unqualified.
