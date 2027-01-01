# Synthetic constant-accumulation activity bounds

Under the stated constant-mass-accumulation model, unsupported activity at mass
depth `m` is `A(m) = A₀ exp(-λ m/r)`, with `λ > 0` in year⁻¹, mass depth in
g/cm², `r > 0` in g/(cm² year), and activities in one common positive unit.
For shallower and deeper measurements `A_s` and `A_d` at distinct depths with
mass difference `Δm > 0`, subtraction on the log scale yields
`r = λ Δm / log(A_s/A_d)`. A finite positive rate exists only if both
activities are positive and `A_s > A_d`. Equal activities require an infinite
rate in the limit; reversed or zero activities do not give a valid positive
rate in this model.

For the explicitly declared joint set consisting of the positive,
strictly-decreasing pairs in closed activity intervals `[s₀,s₁] × [d₀,d₁]`,
the set is nonempty exactly when `d₁ > 0` and `s₁ > d₀`. The sharp activity
ratio supremum is `s₁/d₀`, or infinity when `d₀ = 0`. Its infimum is
`s₀/d₁` when `s₀ > d₁`, and one otherwise. Since `1/log(q)` is decreasing
for `q > 1`, reversing these ratio limits gives the sharp infimum and
supremum of `r`; the corresponding rate boundary is zero or infinity when
the ratio limit is infinity or one. These endpoint limits need not be attained.
This rectangle is a stated joint assumption, not a replacement for known
correlation. For an explicitly supplied finite joint set the implementation
instead takes extrema over the actual pairs without forming cross-pairs.

For the synthetic `λ = 1/2 year⁻¹`, `Δm = 4 g/cm²` examples:

| Shallower and deeper activities | Admitted activity ratios | Rate infimum and supremum |
| --- | --- | --- |
| exact 4 and 2 | exactly 2 | both `2/log(2)` |
| `[4,6]` and `[1,2]` | 2 through 6 | `2/log(6)` through `2/log(2)` |
| `[1,2]` and `[1,2]` | approaches 1 from above through 2 | `2/log(2)` through infinity |
| `[2,3]` and `[0,1]` | 2 through unbounded | 0 through `2/log(2)` |

The expression's endpoints describe possible rates under the given model,
not uncertainty distributions. Independently measured pairs `(3,2)` and
`(6,4)` both have ratio `3/2`; forming their marginal rectangle would add
unobserved combinations and falsely widen the rate range.

## Distinct histories, identical profiles

As a specified deposition-and-decay model, let `t(m)` be the time since
deposition, `r = dm/dt`, `S(t) > 0` the unsupported supply flux, and `F(m) > 0`
the focusing multiplier. In the absence of later migration, assume
`A(m) = [S(t(m)) F(m)/r(t(m))] exp[-λ t(m)]`. Choose `λ = 1 year⁻¹`,
`0 ≤ m ≤ 1 g/cm²`, `F = 1`, and the following two positive histories:

| History | `t(m)` in years | `r` in g/(cm² year) | Supply `S(t)` |
| --- | --- | --- | --- |
| 1 | `m` | 1 | 1 |
| 2 | `2m` | 1/2 | `exp(t/2)/2` |

Both give `A(m) = exp(-m)` in the selected activity units, although their
ages and supply histories differ. A fit to this activity profile cannot by
itself prove constant supply or exclude post-depositional migration. An
independent age model, measured source flux or other qualified physical
constraints could distinguish histories.

![Identical synthetic activities with distinct age histories](constant-accumulation.svg)

The figure uses 101 equally spaced mass depths from 0 to 1. Its left curve is
`exp(-m)`; the right curves are `m` and `2m`. It was generated with matplotlib
3.11.2; the equations, axis units and `test_distinct_histories_have_the_same_activity_profile`
reproduce its underlying values.

For an independent redraw with matplotlib installed:

```python
from math import exp
import matplotlib.pyplot as plt

mass = [i / 100 for i in range(101)]
fig, axes = plt.subplots(1, 2, constrained_layout=True)
axes[0].plot(mass, [exp(-m) for m in mass], label="both histories")
axes[1].plot(mass, mass, label="history 1")
axes[1].plot(mass, [2 * m for m in mass], label="history 2")
axes[0].set(xlabel="Mass depth (g/cm²)", ylabel="Activity (arbitrary units)")
axes[1].set(xlabel="Mass depth (g/cm²)", ylabel="Age (years)")
for axis in axes:
    axis.legend()
fig.savefig("constant-accumulation.svg")
```

## Supply and focusing

At a fixed time and rate, the product `S F` determines activity. For any
positive function `c(t)` for which the transformed quantities remain admissible,
replacing `S(t)` by `c(t)S(t)` and `F(m)` by `F(m)/c(t(m))` leaves the
local profile unchanged. For strictly positive supply and focusing and fixed
`t(m)`, every pointwise multiplicative transformation preserving that product
has this form. Additional source or whole-lake constraints can restrict it.
For a synthetic two-basin lake of equal areas, at zero age and rate one, let
local activities be `3/2` and `1/2`. If a qualified whole-lake inventory
establishes their mean as one and the model fixes mean focusing at one, then
`S = 1`, `F₁ = 3/2`, and `F₂ = 1/2`. The local alternative `S = 3/2`,
`F₁ = 1` would imply a different whole-lake mean and is rejected. This
specific normalization removes that scale ambiguity. It does not distinguish
the two full age/supply histories above: if both basins share either history,
their entire present activity profile and whole-lake inventory remain equal.

No source-qualified Swedish activity profile, supported background, supply
history or whole-lake inventory is asserted by these synthetic controls. A
numerical fit does not establish the model family, physical transport, source
rights or age-depth chronology of a real lake.
