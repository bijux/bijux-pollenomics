# Pooling counts before nonlinear inversion

For a synthetic two-taxon closed panel, forest fraction c and fixed positive
forest/nonforest productivity ratio r give forest pollen probability
p=cr/(cr+1−c). Its exact inverse is c=p/[p+r(1−p)]. On a common site, taxon
axis, background and supported disjoint chronology windows, compare the inverse
of the summed counts with the count-total-weighted average of the two separate
inversions. Count weighting is declared for this comparison; it does not imply
that counts are proportional to elapsed time or deposition.

With r=2 and two equal-count windows, the exact results are:

| Window 1 forest/other | Window 2 forest/other | Pooled inversion | Mean of inversions |
| --- | --- | --- | --- |
| 1/2 | 1/2 | 1/5 | 1/5 |
| 1/2 | 2/1 | 1/3 | 7/20 |

The first is a constant-state control; the second is a changing-state control
with difference 1/60. Windows in the fixture have synthetic supports [0,1) and
[1,2), with two counts and one other-taxon axis. The procedure refuses an empty
subwindow, missing chronology support, mismatched identity or overlapping time
support. It is not an execution of LOVE: it omits multiple taxa, constrained
regional inference, transport and empirical sampling uncertainty. A qualified
Swedish comparison needs matched source/window identities, local and regional
runs, sufficient counts and chronology; no such field result is asserted. See
#2139 and #2130.
