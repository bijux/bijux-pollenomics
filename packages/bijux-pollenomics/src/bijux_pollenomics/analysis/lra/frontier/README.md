# Conditional finite cultivation fronts

This model represents a declared finite graph and does not infer historical
cultivation, crop migration or human migration. A cell is a supplied allowed
unit with positive integer area; every other location is outside the model.
The graph is directed. An edge has a positive length and exact inclusive bounds
on mean propagation speed in length units per tick. An edge can support first
adoption when its source is occupied at a departure tick and the target is
first occupied at a later tick whose travel duration satisfies those bounds.
No intermediate transport or within-edge dynamics are inferred. Each cell can
be adopted once; an optional exclusive end tick represents abandonment.
Without abandonment, a cell remains occupied through the horizon. Multiple
ordered ticks can belong to one reporting period: a positive travel duration
can therefore connect two adoptions in the same coarse period.

A declared introduction event activates all of its named cells at its tick and
is counted once, even if it covers several cells. Events cannot overlap on a
cell; alternative declared events remain distinct hypotheses. An occupied
noninitial cell needs either such an event or an admitted incoming edge.
Possible initial sets are explicit alternative assumptions, not automatically
identified initial conditions. Newly occupied area is the sum of areas for
cells first occupied after tick zero, once each. It differs from the number of
introduction events. Optional budgets constrain the two quantities separately.

For each declared detection, a first-adoption tick plus an integer lag must
lie within the supplied detection interval while that cell remains occupied.
At most one first-detection constraint may be supplied for a cell; independently
combining inconsistent constraints requires a separately qualified model.
An unobserved cell is not treated as a negative observation. Reversed observed
intervals produce an empty feasible family; invalid model domains are refused.
Speed and lag bounds are assumptions, not inferred from pollen. Detection and
adoption are separate events. The finite horizon does not establish a result
outside the declared graph, initial alternatives, events or observation model.

`optimize` enumerates every interval schedule and introduction-event subset,
checks feasibility, and returns two independently minimized objectives with
attaining histories. It reports the complete candidate and feasible counts;
an empty feasible set returns unavailable minima rather than a zero bound.
The default limit is one million candidate schedules and larger instances are
refused rather than silently truncated. The separate `checker.check` rebuilds
the entire finite universe and evaluates the conditions independently. It
rejects changed counts, infeasible or altered witnesses, an invalid minimum,
and a universe beyond its declared limit. The checker verifies the encoded
finite model, not the ecological or empirical validity of its premises.

The [schematic](synthetic-frontier.svg) is generated from `example.py` and
has three abstract cells. In this example, A is initially occupied; B has
area 9 and C area 1. Edges A→B and B→C travel one unit per tick. A report at
C requires detection at tick 2. With no introduction, the attaining path
A→B→C occupies 10 new area units. A declared introduction at C occupies one
new area unit with one event. Exhaustive checking covers 18 candidate
schedules and identifies four feasible schedules. The minimum number of
introductions is 0 and the minimum new area is 1; the minima have different
witnesses. A maximum introduction budget of 0 forces 10 new area units, while
an area budget of 1 requires one introduction. These are arbitrary exact area
units and time ticks, not Swedish area, calendar dates, or observed lakes.

Reproduce the schematic from a checkout with the package on `PYTHONPATH`:

```sh
python -m bijux_pollenomics.analysis.lra.frontier.example > artifacts/synthetic-frontier.svg
python -m bijux_pollenomics.analysis.lra.frontier.example --format=json > artifacts/synthetic-frontier-certificate.json
python -m bijux_pollenomics.analysis.lra.frontier.codec artifacts/synthetic-frontier-certificate.json
```

The input prerequisites for a Swedish application are a source-qualified
physical cell partition and common support, area and coordinate units,
directed adjacency with justified speed bounds, eligible initial-state and
abandonment assumptions, and joint detection and chronology constraints.
None is supplied by the synthetic demonstration. A pollen detection alone is
not proof of cultivation or an independent introduction. See also the
physical-suitability and area questions in issues #2584 and #2579.
