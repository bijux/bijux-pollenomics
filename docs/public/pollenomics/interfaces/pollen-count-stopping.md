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
unit error losses, no observations have risk `1/2`. A perfect one-count
channel has risk zero if its cost fits the budget. A channel with sensitivity
and specificity both `1/2` has risk `1/2` even after four counts because its
observation distribution is identical under both hypotheses. With sensitivity
and specificity `9/10`, three fixed counts have exact risk `7/250`; a separate
path enumeration verifies it. Unequal costs and an over-budget alternative are
checked explicitly. These are not Swedish calibration data or a universal
claim about counting: laboratory classification error, prior, costs,
independence and admissible stopping rules require independent qualification.
