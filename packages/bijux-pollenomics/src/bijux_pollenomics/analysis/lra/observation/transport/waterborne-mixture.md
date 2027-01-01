# Conditional waterborne-input tipping on one taxon panel

For nonnegative airborne input amounts `aᵢ` with positive total `A`, a
nonnegative additional water flux `λ`, and a nonnegative water composition
`qᵢ` summing to one on the **same named taxon panel**, the mixed fraction is
`(aᵢ+λqᵢ)/(A+λ)`. These are conditional modeled amounts, not recovered
historical grain counts. The calculation refuses a positive water flux without
a qualified panel composition. With zero extra input, no water profile is
needed. It does not infer or estimate the flux from a fit.

For two named taxa, equality occurs when
`a₁−a₂+λ(q₁−q₂)=0`; the exact nonnegative root is the first finite tipping
flux, or no such root exists. The all-equal case is already equal at zero.
With synthetic airborne amounts `(3,1)`, zero water gives `(3/4,1/4)`.
Proportional water `(3/4,1/4)` preserves those fractions for any flux. Opposed
water `(0,1)` reaches equality at flux 2 and reverses the ordering by flux 4.
This compares all cases on the same panel, without assuming the water input is
proportional to airborne composition.

This advances only the conditional tipping control in #1763. The retained
Bussjösjön samples predate the cited later stream diversion and are not a
before/after experiment. Core-to-basin identity, historical inflow, transport,
source-specific taxon profiles, flux bounds and permissions remain to be
qualified. The synthetic example does not establish that any specific grains
arrived by water or substitute waterborne fractions from another catchment.
