# Conditional chronology discrimination and misspecification

These are synthetic models. Event times below are in arbitrary common time
units, observations are binary, and no calibration curve, sediment law or
real chronology is qualified by the example. Shared calibration, observation
support and priors must be supplied and checked before a real application.

For a dated-control pair, draw one Bernoulli variable B with probability p and
observe `(B,B)`. The two controls have covariance `p(1-p)`; they are not two
independent replicates. Compare models p=1/4 and q=3/4 with equal prior costs.
Their only possible outcomes are `(0,0)` and `(1,1)`, with likelihood ratios
Pq/Pp of 1/3 and 3, respectively. Total variation is 1/2, so the optimal equal-
prior error is `(1-TV)/2=1/4`. A single likelihood ratio is evidence for that
outcome, not a guarantee of model separation. If the event dates are 0 and 2,
the two-point inequality gives maximum expected absolute time loss at least
`(2/2)*(1-TV)=1/2`: for every estimator, the sum of its absolute errors at the
two dates is at least 2 pointwise, and the common mass is `1-TV`. When the
observation laws coincide, the bound is 1 and discrimination is impossible
despite the different event dates. This uses the explicitly stated sediment
observation law and loss, not numerical posterior precision.

For a misspecified Bayesian control, independent sediment observations have
true success probability p=3/4 and event date 2. The admitted model family is
q1=1/2 with event date 0 and q2=1/4 with event date 1, each with prior 1/2;
the generating law and date are absent. The log-likelihood ratio per
observation converges almost surely to
`(3/4)*log(2)+(1/4)*log(2/3)=log(16/3)/4 > 0` by the strong law. Hence q1 is
the unique KL minimizer in this finite family and its posterior tends to one,
although its event date differs from the true date. On a reproducible sequence
of 3m successes and m failures, the likelihood ratio is `(16/3)^m` and the
exact posterior is `16^m/(16^m+3^m)`; the executable rational control checks
this sequence, not convergence for every finite sample. Concentration does not
establish correct model specification or causality. See #2605, #2618 and #2594
for related calibration, shared chronology and observation-law questions.
