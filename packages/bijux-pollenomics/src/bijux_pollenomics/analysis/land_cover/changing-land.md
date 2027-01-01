# Cover means on changing land support

Use one common area C>0, exited area E≥0 and entered area I≥0, all in the
same independently qualified physical-area unit. Let c₀,c₁ be cover fractions
on common land and e,i the fractions on exited and entered land. The period
means are `μ₀=(Cc₀+Ee)/(C+E)` and `μ₁=(Cc₁+Ii)/(C+I)`. Adding and
subtracting `Cc₁/(C+E)` gives

`μ₁−μ₀ = C(c₁−c₀)/(C+E) + Cc₁[1/(C+I)−1/(C+E)] + Ii/(C+I) − Ee/(C+E)`.

The terms are respectively common-land change, reweighting under this
reference convention, entering land, and exiting land. A newly emerged parcel
has no fabricated earlier cover. This decomposition is an accounting identity,
not a causal attribution; the common land population must be defined from
qualified historical masks rather than inferred from vegetation.

For C=1, E=0, I=1, common cover unchanged at 1/2, and entered cover 1,
the old and new means are 1/2 and 3/4. Common-land change is zero, while
reweighting is −1/4 and entry contributes +1/2. If all present land has
constant cover 1/2, changing area alone leaves the mean unchanged. If I=E=0,
the result reduces to the fixed common-domain cover change. Empty common
support, negative areas and invalid cover fractions are refused; a wholly
unmatched land population needs a different explicit convention.

This synthetic identity advances the separate coastline/cover obligation in
#2141. Dated Swedish masks, physical area measure, source chronology and
unobserved cover remain necessary before computing an empirical result.

The function requires `None` for a period-specific land component with zero
area and refuses missing cover on positive area. This distinguishes absent
support from an observed zero cover; it does not infer unobserved cover.
