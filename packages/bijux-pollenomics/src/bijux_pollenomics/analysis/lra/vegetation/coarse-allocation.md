# Coarse pollen group and fine-response uncertainty

Suppose an observed coarse group has pollen fraction g and two disjoint fine
taxa with positive response coefficients r₁,r₂. The remaining disjoint panel
has fraction h=1−g and a stated positive response r₀. For one common allocation
x∈[0,g] of the observed group to the first taxon, inverse-corrected grouped
cover is

`C(x)=[x/r₁+(g−x)/r₂] / [x/r₁+(g−x)/r₂+h/r₀]`.

Its numerator is affine in x and its ratio to the positive denominator is
nondecreasing in that numerator, so both extrema occur at x=0 or x=g. These
endpoints are feasible witnesses; equal fine responses make the result
allocation-invariant. For g=h=1/2, `(r₁,r₂,r₀)=(1,2,1)` gives [1/3,1/2],
while `(1,1,1)` gives exactly 1/2. A zero group mass gives zero cover and a
zero remaining panel gives one; no missing group is silently counted as zero.

`group_cover_bounds` requires one closed denominator, positive exact responses
and distinct caller-supplied fine and other taxon identities. Identical labels
are refused, but distinct names do not establish disjoint concepts: the caller
must independently exclude parent–child and other conceptual overlap. This
is an exact diagnostic for a stated diagonal inverse model, not a generalized
LOVE or REVEALS certificate. It advances the fine-allocation obligation in
#2180. Source taxonomies, nesting conventions, missing parameters and Swedish
regional inputs require independent qualification before application.
