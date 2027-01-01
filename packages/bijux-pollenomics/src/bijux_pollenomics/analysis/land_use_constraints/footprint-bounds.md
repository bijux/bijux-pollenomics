# Finite cultivation footprints

Cultivation is represented by a Boolean state for each indivisible cell in
each period. Cell areas, period durations, area bounds, optional pairwise
overlaps, and adjacent-period symmetric-difference limits are exact rational
inputs in common physical units. Area-time is the sum of area multiplied by
period duration. The distinct footprint is the union of occupied cells; the
persistently cultivated area is their intersection. Neither quantity is the
number of cereal crops, and neither is inferred directly from pollen.

The consumer enumerates the Cartesian product of the explicitly permitted
per-cell histories and checks every constraint on each complete joint history.
Each finite nonempty family therefore has attained extrema, supplied with full
witnesses. The cap applies to the entire candidate family before enumeration;
exceeding it is an error, never an optimality or infeasibility claim. An empty
family is returned separately. Cell-specific admissible histories can encode a
qualified finite rotation automaton, including minimum fallow. Such rules and
temporal occupancy must be supplied independently. Discrete cell models are
not treated as continuous linear programs, and a feasible schedule alone is not
a global optimality certificate.

For two synthetic unit-area cells, two unit-duration periods with exactly one
cell cultivated in each period and a symmetric-difference limit of two have
area-time two. Reusing one cell yields union one and intersection one;
alternating cells yields union two and intersection zero. If each cell must
alternate, both admissible histories have union two and intersection zero. With
three periods and four unit cells, each period area two and each pairwise
intersection one, both a zero triple intersection and a triple intersection
of one are possible. These rational examples are reproducible in
`test_footprint.py` and illustrated in [the synthetic figure](footprint-bounds.svg).
If a period is missing, its declared interval remains unconstrained rather than
being silently set to zero. Incompatible period and turnover restrictions yield
an empty family, distinct from missing evidence.

On an atomless finite land domain of area M, measurable sets with areas aₜ
have common intersection between `max(0, Σaₜ − (T−1)M)` and `min(aₜ)`.
The upper bound follows by containment in each set and is attained by nested
sets. For the lower bound, the complements have areas `M−aₜ`; their union is at
most the sum of those areas and at most M. Arrange those complements as
consecutive intervals on a circle of circumference M, wrapping as needed: their
union has measure `min(M, Σ(M−aₜ))`, so its complement attains the lower bound.
This construction requires an atomless domain; it does not justify splitting
indivisible grid cells. Area intervals or rotation constraints instead require a
joint feasible history such as the finite model above.

The examples are synthetic. Source-qualified Swedish cell geometry, historical
cultivation observations, chronology and independently supported turnover and
rotation constraints are missing. Pollen window aggregation and cereal occupancy
are separate questions, including #2545 and #2544; distinct land cultivated at
least once must not be confused with area-time or continual cereal cropping.
