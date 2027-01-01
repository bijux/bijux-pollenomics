---
title: Pollen counts under a declared stopping rule
audience: reader
type: guide
status: canonical
owner: bijux-pollenomics-docs
last_reviewed: 2027-01-01
---

# Pollen counts under a declared stopping rule

The synthetic binary model in `stopped_counts` assumes independent, identically
distributed observations with target probability `p`. Counting stops at the
first of a target count `k` or total cap `C`. If both happen at the same
observation, the reported cause is `target`. A path ending before either stop,
a path continuing after it, or missing stopping metadata is refused.

An ordered stopped path with `s` target and `f` other observations has
probability `p^s (1-p)^f`. If only the stopped counts are retained, the order
information is lost and compatible paths must be summed:

- On reaching `k` at total `n`, the last observation is a target. There are
  `choose(n-1,k-1)` compatible paths.
- On reaching the cap with `s < k`, there are `choose(C,s)` compatible paths.

For synthetic `p=1/2`, target 2 and cap 3, the exact path probabilities sum to
one. The implementation verifies target and cap outcomes separately. At
`k=2,n=3`, the stopped and fixed-total combinatorial factors are 2 and 3.
Both factors are independent of `p`, so likelihood ratios between two `p`
values agree for this declared rule. This does not make every fixed-total
frequentist procedure calibrated under every optional stopping rule.

As one small calibration control, the fixed-`n` inclusive upper-tail rule at
level `1/2` rejects the target-reaching paths of lengths two and three under
this specific null; their combined probability at `p=1/2` is exactly `1/2`.
This is a check of that example, not a general stopping theorem. A separate
fixed-total control enumerates all paths for `n=2`.

No qualified laboratory stopping protocol is asserted here. The constant
probability, independence, complete binary categories and known stopping rule
are model assumptions. A final total alone does not establish that a laboratory
used this rule, and taxonomic error or sequential parameter-dependent choices
need a different qualified model.

## Synthetic counting effort and classification error

`detection_design` compares a finite list of fixed-total or target-or-cap
rules under a declared two-hypothesis prior and decision losses. For each
hypothesis it combines prevalence with explicitly calibrated sensitivity and
specificity, enumerates the rule's terminal count statistics and chooses the
lower posterior-weighted loss at each statistic. The result is prior expected
loss under that specific IID model, not a minimax or frequentist guarantee.
Budget feasibility uses the cap times per-count cost, a worst-case expenditure;
all equal-risk optimal designs are retained. Missing calibration is refused.

In a synthetic test with equal priors, prevalence hypotheses zero and one, and
unit error losses, the allocation table is:

| Design | Sensitivity and specificity | Maximum cost | Expected loss |
| --- | --- | ---: | ---: |
| no counts | 1, 1 | 0 | 1/2 |
| one fixed count | 1, 1 | 2 | 0 |
| four fixed counts | 1/2, 1/2 | 4 | 1/2 |
| three fixed counts | 9/10, 9/10 | 3 | 7/250 |
| target two, cap three | 9/10, 9/10 | 3 | 7/250 |

The `1/2` channel cannot distinguish the hypotheses even with four counts.
A separate enumeration of fixed-length paths checks the `7/250` result.
Unequal costs and an over-budget alternative are checked explicitly. These are not Swedish calibration data or a universal
claim about counting: laboratory classification error, prior, costs,
independence and admissible stopping rules require independent qualification.

For the `9/10` channel, a fixed three-count outcome with zero target counts
has conditional probabilities `729/1000` under the first hypothesis and
`1/1000` under the second. Under the stated equal prior and unit losses, the
first decision has lower conditional risk. This is a model-conditioned
decision; a zero observed count does not prove ecological absence. Outcomes
with zero probability under the declared prior have no decision attached.

When calibration is uncertain but a finite family of possible channels is
explicitly supplied, `minimax_calibration_policy` enumerates one common
terminal decision policy and minimizes its worst expected loss across those
channels. It does not let the decision adapt to the unknown channel. In the
synthetic one-count comparison, the known `9/10` channel has Bayes risk
`1/10`; admitting an additional `1/2`-sensitivity, `1/2`-specificity channel
raises the finite-family minimax risk to `1/2`. This is conditional on the
listed alternatives and does not characterize completely unknown calibration.

The finite allocation comparison can also combine explicitly conditionally
independent sites, retaining each site's channel, count cap, cost and stopping
rule. In the synthetic `9/10` channel example, one count at site A has risk
`1/10` and maximum cost 1. One at A plus two at B has risk `7/250` and
maximum cost 3; it is selected over the one-site allocation at budget 3, but
is infeasible at budget 2. This joint model assumes conditional independence
of site observations and calibrated channels. It does not claim real lakes,
shared calibration errors or scientific samples satisfy those assumptions.
