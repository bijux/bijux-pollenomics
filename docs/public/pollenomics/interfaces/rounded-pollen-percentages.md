---
title: Rounded pollen percentages and count witnesses
audience: reader
type: guide
status: canonical
owner: bijux-pollenomics-docs
last_reviewed: 2027-01-01
---

# Rounded pollen percentages and count witnesses

A rounded percentage is not an observed count. The bounded comparison in
`bijux_pollenomics.analysis.lra.inputs.rounded_counts` enumerates integer
compositions consistent with an explicitly declared sample-size range and
rounding rule. It does not infer a sample size, replace a source observation,
or establish a sampling model.

The supported convention rounds nonnegative percentage values to the nearest
decimal grid point, with exact half-grid ties rounded upward. For grid width
`q`, a reported percentage `r` admits a count `c` at total `N` precisely when
`r - q/2 <= 100*c/N < r + q/2`, subject to `0 <= c <= N`. Counts are integers,
`N` is positive, and the counts on the complete declared taxon axis sum to
`N`. Values use exact rational arithmetic. A partial axis or a different
source rounding convention needs a separate contract.

For example, `(50%, 50%)` with whole-percentage rounding is consistent with
`(1, 1)` at `N=2` and `(2, 2)` at `N=4`. Under an additional independent
binomial assumption, the variance of the first sample proportion is `1/8`
for the former and `1/16` for the latter; the percentages alone do not supply
that assumption. At `N=8`, an exact `12.5%` rounds to `13%`, not `12%`, under
the stated convention. A reported zero can still admit a positive count.

A finite total range returns its complete consistent witnesses, including an
empty set for an incompatible report. An omitted upper total is refused rather
than silently truncated. Separately, the unbounded check intersects the exact rounding bins with the
100-percent simplex. It returns either an impossibility result or an exact
rational witness. Every positive integer multiple of a verified witness has
the same percentages, so a feasible report has no finite upper total when no
upper bound is imposed. Exclusive upper bin endpoints remain exclusive. The verifier
does not claim that those scaled counts were observed.

The independent control enumerates small integer compositions and rounds them
with a separate exact formula. It checks boundary ties, rounded zeros, known
and unknown totals, incompatible reports and multiple feasible counts. No
Swedish record is claimed here: source methodology, taxon completeness and
access must be qualified before applying this convention to a source.
