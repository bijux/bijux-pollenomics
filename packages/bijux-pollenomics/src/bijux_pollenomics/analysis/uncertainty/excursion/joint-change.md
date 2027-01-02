# Joint change and positive-area support

This is an exact synthetic finite experiment, not a Swedish reconstruction or
an empirically calibrated confidence interval. The two modeled cells have
areas 1/10 and 9/10 area units. Their change Δ is a dimensionless cover-fraction
difference in [−1,1], and `Q=Σ aᵢΔᵢ` and `A₊=Σ aᵢ1{Δᵢ>0}` both have area
units. Zero change is excluded by the strict threshold. Missing spatial support
is not filled with zero: the model requires a complete, positive-area axis.

The sampling model is a declared finite family of complete fields with a joint
probability law on named observation outcomes. Every row below assigns outcome
`shared` probability 1/2 and its own named outcome probability 1/2. This is a
joint observation law on the entire two-cell field; no cell independence is
assumed. The outcome support is inverted to retain every state that could have
generated it. For each true state, every outcome of positive probability retains
that state, so the support region covers the true `(Q,A₊)` with probability
one. Taking the intersection and union of positive cells across the retained
states yields simultaneous inner and outer sets with the same coverage. This is
a conservative construction whose guarantee is only for the stated family.

| State | Cell 0 Δ (area 1/10) | Cell 1 Δ (area 9/10) | Q | A₊ | Named outcome |
|---|---:|---:|---:|---:|---|
| gain | 1 | −1/18 | 1/20 | 1/10 | gain |
| zero | 0 | 0 | 0 | 0 | zero |
| loss | −1 | 0 | −1/10 | 0 | loss |

| Synthetic receiver | Synthetic sample pair | Modeled support | Observation contract |
|---|---|---|---|
| site-0 | site-0-old, site-0-new | cell 0, common old/new periods | One component of the jointly reported outcome |
| site-1 | site-1-old, site-1-new | cell 1, common old/new periods | One component of the same jointly reported outcome |

These identifiers describe complete synthetic support, not retained pollen
records. The modeled observation is coarsened to the joint outcome label in
the table; it does not supply independently observed cell-level values.

For `shared`, the inner set is empty, the outer set contains cell 0, and the
joint region contains the three paired `(Q,A₊)` values above. Thus no claim
that both Q and A₊ are strictly positive follows from that region. For `gain`,
the region is only `(1/20,1/10)` and the compound positive claim holds. A
threshold equal to either value is not strictly exceeded. The gain example
also shows positive national net change while only one tenth of area has
positive local change. The exact executable check enumerates every outcome for
each state independently of its selected region and checks both set inclusions
and the paired quantities. The [map](joint-change.svg) displays the two
synthetic cells; its boundaries are not geographical coordinates.

For a general measurable finite positive-area domain of total area M and
`−1≤Δ≤1`, write `A=|{Δ>0}|` and `Q=∫Δ`. Since `Q≤∫{Δ>0}Δ≤A`, positive
Q implies `A≥Q`. Also `Q≥−(M−A)`, so `A≤M+Q`, and `0≤A≤M`. On an
atomless domain these give sharp bounds with strict-boundary qualifications:
for `0<Q≤M`, `Q≤A≤M`, both attained; take Δ=1 on area Q and zero elsewhere
for the lower bound, or constant Q/M for the upper. For `Q=0`, A=0 is attained
and the supremum M is approached but not attained by a positive-measure
negative region shrinking to zero. For `−M<Q<0`, A=0 is attained and the
supremum M+Q is approached, but is not attained when A>0: positive Δ on that
set makes `Q>−(M−A)`. At Q=−M, A=0. These continuous-domain extrema need not
be attainable on a fixed discrete grid; the finite region above is computed
only from its declared cells and states. Arbitrarily small A with Q>0 requires
Q itself to approach zero under the unit amplitude bound.

No source-qualified Swedish cell mask, pollen-site/sample support, coherent
chronology, cereal taxon definition or calibrated joint error law is supplied
here. Those inputs and their permissions must be established before producing
national tables, maps or coverage statements. Coordinate #2579, #2640 and
#2646; a pointwise probability map alone is not a simultaneous excursion set.
