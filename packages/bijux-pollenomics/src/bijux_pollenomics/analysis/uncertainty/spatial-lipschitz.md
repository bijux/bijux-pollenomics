# Conditional spatial regularity and national cover

This is a synthetic finite metric, not an admitted Swedish land mask or a
measured spatial regularity constant. Distances use an arbitrary common length
unit, cover is a dimensionless fraction and `L` is inverse length. Let `v` take
values in `[0,1]`, be `L`-Lipschitz on a nonempty metric space, and satisfy
interval observations `[l_j,u_j]` at named points `x_j`. The pointwise bounds
are `lower(x)=max(0,max_j(l_j−L d(x,x_j)))` and
`upper(x)=min(1,min_j(u_j+L d(x,x_j)))`. Any admissible field lies between
them. Each envelope is itself `L`-Lipschitz: each cone is, and finite maxima,
minima and truncation preserve the same bound. If `lower(x_j)≤u_j` and
`upper(x_j)≥l_j` for every observation, both envelopes meet every interval;
the condition is also necessary. They are therefore attainable witnesses and
the pointwise bounds are sharp on the declared domain. Empty observations,
invalid metrics and inconsistent intervals are refused rather than assigned a
national result. A missing observed point is not a measured zero.

For the finite control at positions `0,1,2,10` with unit weights, observe
cover `1/5` at 0 and `4/5` at 2, use `L=3/10`, and retain the distant point
at 10. The envelope is `[1/5,1/5]`, `[1/2,1/2]`, `[4/5,4/5]`, `[0,1]`;
the area-mean range is `[3/8,5/8]`. Without regularity on the same mask and
observations it is `[1/4,3/4]`. The area rule here is the exact weighted mean
on four declared equal-area cells; it is not an integral over an unqualified
physical domain. `L=1/10` is inconsistent for the two observations, and
`L=0` permits only a common constant where observation intervals overlap.
The [uncertainty map](spatial-lipschitz.svg) shows the four paired bounds; its
coordinates are checked against the exact fixture in tests.

For a separate continuous bounded-variation formulation, let Ω be a bounded
Lipschitz domain, impose `0≤v≤1` almost everywhere and `TV(v)≤K`, and use
finite-area linear observations `∫_{A_j}v` with measurable `A_j`. Uniform
`L¹` and variation bounds give relative compactness in `L¹`; the box and
integral interval constraints are closed in `L¹`, and total variation is
lower semicontinuous. If their intersection is nonempty, it is compact and the
area mean, an `L¹`-continuous functional, attains its extrema. The boundary is
free; an added trace constraint requires its own closure argument. Point
values are not well-defined continuous observations on general BV equivalence
classes. The finite-grid code above is not a proof of this continuous result.

No defensible Swedish `L`, variation budget, common time window or qualified
area weights are assumed. Treat the regularity-constrained range as a
sensitivity to declared assumptions, not extra pollen evidence. See #2143,
#2570 and #2550 for source coverage and mask ownership.
