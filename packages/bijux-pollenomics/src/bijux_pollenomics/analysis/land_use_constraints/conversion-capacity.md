# Labor and conversion capacity in a finite model

Each indivisible cell has a positive physical area, an initial cultivation
state, an interval production amount and stated conversion and maintenance
labor costs. Labor is a renewable budget per interval; conversion and
maintenance compete for the same budget. Cultivation in a cell produces its
declared interval output, with declared external imports, and the resulting
supply must meet interval demand. A Boolean cell history can encode a coupled
land-state or rotation constraint. Each interval admits at most its specified
inflow rate times its positive duration, shared with an explicitly stated
competing transition. All quantities use caller-declared consistent units.

The solver checks every joint combination of the admitted finite cell
histories. It returns an attaining schedule for the maximum *distinct initially
uncultivated* area that becomes cultivated at least once. Re-conversion counts
once in this objective but each false-to-true transition contributes again to
gross inflow. The end-state net gain can be smaller than either. An interval
whose gross inflow plus competing flow exceeds rate times duration is refused,
so a trajectory needing more cumulative conversion than the sum of its
interval capacities cannot be feasible. An empty family means the stated model
has no feasible schedule. Reaching the search cap is an error, not a bound.

For the reproducible synthetic control in `test_conversion_capacity.py`, two
unit-area cells each need one unit of conversion labor, zero maintenance labor
and produce one unit. With zero imports and zero minimum demand, the exact
upper bound on newly cultivated area is:

| Labor budget | 0 | 1 | 2 |
| --- | ---: | ---: | ---: |
| Attained new area | 0 | 1 | 2 |

The same cases are shown in [the synthetic sensitivity figure](conversion-capacity.svg).
Zero-cost cells may be cultivated at zero labor; a positive maintenance cost
can still make cultivation infeasible. At labor one, demand two is infeasible
for these two equal-cost cells. A single cell with the history cultivated,
uncultivated, cultivated has distinct new area one and gross inflow two. If a
competing transition consumes all first-interval flow capacity, or if the
first interval has only half the capacity needed, that history is infeasible.
These controls certify only the declared finite assumptions.

No qualified Swedish settlement-derived labor capacity, historical conversion
cost, demand, import, yield or land-state evidence is supplied here. Settlement
records are not population or labor counts; pollen is not a production or
labor observation. Model infeasibility is not a conclusion that a historical
population could not cultivate land. These missing inputs must be independently
qualified before application, alongside the capacity and production questions
in #2584, #2747 and #2803.
