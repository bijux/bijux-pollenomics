# Pollen, modeled cover and scenario directions

For each declared paired support, calculate the direction within each of three
separate axes: pollen share, modeled vegetation cover and scenario cropland.
The axes all use unit fractions in this synthetic control, but their quantities
are not interchangeable and are never subtracted from one another. A matched
site, periods, pollen denominator, taxon concept and modeled target must be
qualified independently by the caller. A missing endpoint gives an unavailable
direction; two positive detections alone do not specify a change.

In the synthetic pair pollen `(1/10,1/5)` and modeled cover `(1/5,3/10)`
both rise, while scenario cropland `(1/2,2/5)` falls. The three reported
signs are increase, increase and decrease. An unsupported pollen endpoint
stays unavailable rather than being treated as no change, and an explicit
nonmatched-support flag refuses the comparison. Exact fractions make these
arithmetic signs deterministic; they are not uncertainty-supported trends.

This advances the separate-direction requirement in #2159. Source-qualified
Swedish site/windows, chronology, observed effort and denominator, taxonomic
mapping, model output support and uncertainties remain prerequisites.
