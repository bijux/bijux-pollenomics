# Conditional basin-exclusion sensitivity

For a fixed declared target, let `Ω` be a finite nonempty set of **joint**
chronology, productivity, geometry and land-cover states. Each state supplies
one before and after target value, area-weighted cell covers on the same fixed
target support, and predictions for every named observation. The target support
and cell areas are identical across states and do not change after exclusion.
An observation belongs to exactly one declared physical basin and has an
exact closed admissible interval. For each basin exclusion `E` of size at most
`k`, a state is feasible if every observation outside `E` admits its prediction.
The conditional lower bound is the minimum of `after − before` over all feasible
pairs `(E, state)`. The exclusion changes only the constraints; it does not
change the target or select chronology, productivity and geometry separately.
Excluded evidence is not interpreted as zero. A basin with multiple records
loses all its records together. A conflict row has no compatible state. If
all evidence is excluded, the global bound is unresolved rather than inferred
from an unsupported empty population.

`assess` enumerates each allowed exclusion and each joint state, with a limit
of one million candidate pairs. The table records compatible state IDs,
attaining witnesses, model conflicts and no-evidence cases. The separate
`checker.check` reconstructs the complete subset and state universe and checks
each row and the global minimum independently. This is exact for the finite
represented family; it is not a confidence interval and does not establish
that the supplied states, bounds or physical-basin assignments are complete.
An excluded lake can be invalid for many different reasons, and robustness to
`k` basin exclusions does not bound a shared error affecting all lakes.

The [synthetic table](synthetic-exclusions.csv) and
[figure](synthetic-exclusions.svg) use three invented basins, four observation
records and two joint states. Basin A owns two records. State `increase` has
fixed target `2/5 → 3/5`, while `decrease` has `3/5 → 2/5`; each represents
two invented equal-area target cells with the same corresponding cover values.
Thus the complete **modeled** target area is one arbitrary area unit in either
state; no Swedish national-land coverage is asserted. All four records are
compatible only with `increase`. Removing A removes both A records and admits
`decrease`, reversing the target bound from `+1/5` to `−1/5`. Removing B or C
does not. The table reports remaining source basins and records alongside the unchanged
synthetic target cell count and area. These are not Swedish national-land area. Shared scenario IDs encode common chronology, calibration and geometry
within each state. They do not quantify the support of a real calibration law.
An additional tested shared-error state shows that a negative alternative can
remain even when no basin is removed. A positive-only family, inconsistent
observations, `k=0`, `k=2` and `k` at the basin count are also checked.

For a different estimand, suppose a fixed weighted mean of bounded record values
`xᵢ∈[0,1]` has total positive weight `W`, and the records of basin `j` have total
weight `wⱼ` with `0<wⱼ<W`. Let `m` be the full mean and `m₋ⱼ` the mean after
removing **all** records of basin `j`. Direct algebra gives
`m₋ⱼ−m = (wⱼ/W)(m₋ⱼ−mⱼ)`, where `mⱼ` is the within-basin weighted mean.
Consequently `|m₋ⱼ−m|≤wⱼ/W`. The bound is sharp: put every removed value at
one and every retained value at zero, or reverse them. `delete_basin` checks
positive exact weights, record ownership, bounded values and nonempty retained
weight; it returns both means, signed influence and the bound. Unlike the
fixed-target feasibility calculation above, deleting data here **changes the
represented weighted-mean population**. The identity must not be transferred
to a nonlinear REVEALS calculation or a changed normalization: those require
re-running the supported estimator with its own joint source assumptions.

Reproduce the figures in an installed checkout:

```sh
python -m bijux_pollenomics.analysis.uncertainty.regional.basin_exclusion.example csv
python -m bijux_pollenomics.analysis.uncertainty.regional.basin_exclusion.example svg
```

A Swedish application requires a source-qualified physical basin set and alias
mapping, a fixed national target and support, joint chronology/PPE/geometry
families, observation models, permissions and a nonempty retained population.
Those inputs are not supplied here. See #2143, #2558 and #2646 for the
corresponding evidence and national-target questions.
