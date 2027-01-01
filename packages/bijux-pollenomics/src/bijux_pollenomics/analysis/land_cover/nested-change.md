# National change with a common nested-cover allocation

Take two equal-area cells with cereal and other-open cover as disjoint
components; total open cover is their sum. In the represented cell, cereal
changes by +1/10 and other-open by −1/10. In the unrepresented cell, consider
transfers of −1/20 or +1/20 between cereal and other-open while keeping the
remaining cover fixed. Both endpoint histories are feasible with before-period
cereal and other-open fractions 1/2 in that cell; the represented cell starts
at (3/10,3/10). For each joint state, national changes are area-weighted on
the same fixed two-cell denominator.

| Missing-cell cereal transfer | National cereal | National other-open | National total open |
| --- | --- | --- | --- |
| −1/20 | +1/40 | −1/40 | 0 |
| +1/20 | +3/40 | −3/40 | 0 |

Thus cereal change ranges from +2.5 to +7.5 percentage points and other-open
from −7.5 to −2.5 points. Their paired sum is exactly zero; combining the
component endpoints from different states would instead create a spurious
[−5,+5] percentage-point interval. The extrema are attained by the rows above.
Empty scenario sets and cover sums above one are refused as conflicts, not
converted into national directions. `changes` retains each complete scenario
and uses exact rational area weights.

This is the synthetic two-cell acceptance control in #2143, not a Swedish
national bound. Real source support, the fixed land mask, cross-period
constraints and permitted missing-area allocations remain necessary. A
nonempty family containing both signs would leave the direction unresolved.
