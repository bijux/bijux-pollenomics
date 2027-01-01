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

## Ambiguous native taxon categories

A separate finite check, `taxon_allocations`, starts from declared integer
native counts and a source-to-target relation. It enumerates integer allocations,
retains each source-to-target row and conserves each source count. Target bounds,
when supplied, filter this joint population; an empty result is an incompatible
set of declared constraints, not evidence of biological absence. Source atoms
must be disjoint. A caller may explicitly retain disjoint children and omit
an overlapping parent only after `reconcile_nested_categories` verifies exact
atom coverage, equal aggregate count and compatible target mappings. Partial
or inconsistent overlaps are refused rather than counted twice.

In a synthetic example, native group `a` contains two observations that can map
to cereal or grass, and native group `b` contains one observation mapped only
to grass. The feasible target totals are `(0, 3)`, `(1, 2)` and `(2, 1)`.
The cereal bounds are zero and two, each attained by a reported integer
lineage. Extrema are derived from the complete declared finite region, not a
caller-selected subset of witnesses. An independent checker verifies row conservation, allowed mappings
and target totals without enumerating the allocation space. A fractional expectation such as one cereal from an assumed mixture
is a derived expectation, not a recovered observation. The implementation
refuses large enumeration spaces rather than returning partial bounds.

This example does not establish a Swedish taxonomic crosswalk. Native source
identities, overlapping category semantics and any allocation probabilities
require separate source qualification.
