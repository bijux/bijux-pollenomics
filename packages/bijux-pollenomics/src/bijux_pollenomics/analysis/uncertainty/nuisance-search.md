# Searching over an alternative-specific parameter

In a finite experiment let the statistic be the maximum of the declared scores
over a finite alternative parameter set. The searched parameter need not be
defined under the null. For each observed outcome, the checker evaluates the
upper-tail probability, including all ties, under every declared null law and
returns their supremum. Rejecting when that p-value is at most α has probability
at most α under every law in the stated finite null family: for each null law,
the supremum p-value dominates its own discrete upper-tail p-value, which is
super-uniform. This requires the null family and complete observation space to
be supplied; it says nothing about omitted null models.

As a synthetic control, observe two independent binary variables with common
success probability q under the null. Let q be either 1/4 or 1/2, and search
two alternative-specific scores X and Y by taking their maximum. At q=1/2,
the probability that the maximum equals 1 is 3/4. A pre-specified direction X
has probability 1/2 of equalling 1. Thus using the latter threshold after the
search would reject with probability 3/4 rather than 1/2. In the separately
specified regular control, the direction is fixed before observing data, so its
exact null distribution is appropriate. The supremum p-value for the three
searched outcomes with at least one success is 3/4, with ties retained, and
the zero outcome has p-value 1. The test is conservative at α=1/2 and has
size at most α for the complete declared null family, including α=0 or 1.

For a regular identifiable-nuisance control, suppose instead that X and Y
are independent Bernoulli(q) with common unknown q strictly between zero and
one. The marginal distribution of Y identifies q in this stated model. Given
X+Y=1, the two outcomes 01 and 10 have equal probability q(1−q), so a
directional rejection on 10 has exact conditional size 1/2 for every q; its
unconditional size q(1−q) is at most 1/4. The checker verifies this for
several rational q values. At q=0 or q=1 the conditioning event has zero
probability and is refused. Identifiability from the distribution does not
mean one realized Y exactly estimates q.

The corresponding regular directional alternative has independent
`X~Bernoulli(q+δ)` and `Y~Bernoulli(q)`, with `0<q<1` and `0<q+δ<1`;
the null is δ=0. The law of Y identifies the same nuisance q under both
hypotheses. For q=1/4 and δ=1/4, the conditional probability of 10 given
X+Y=1 is 3/4, rather than the null value 1/2. This specifies the parameterized
alternative and its nuisance instead of merely dropping the searched direction.

This is a synthetic probability table. A source-component application needs
qualified likelihoods, sampling support, nuisance domains and the actual
model-selection procedure. Calibrated rejection does not prove that an omitted
physical pollen source exists.
