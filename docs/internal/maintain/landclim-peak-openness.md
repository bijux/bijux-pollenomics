# LandClim peak openness

The [public comparison and curve](../../public/pollenomics/science/landclim-peak-openness/README.md) shows all eight windows and the represented cell-peak areas.

The Swedish landscape-history producer emits `peak-openness.json` alongside
its existing trajectories. It compares the highest area-weighted regional OL
mean with the number and area fraction of fixed cells whose own maximum falls
in each of the eight native windows from 0–3200 BP. It uses the same five
latitude bands, eligible-cell intersection and spherical full-cell weights as
the fixed-recent trajectory. Whole cells are assigned by their centers; the
result is modeled cover on represented support, not national land area.

Read ties from the original PANGAEA 937075 `OL` decimal tokens. Regional
ranking uses exact rational arithmetic over those decimals and the existing
binary64 area weights; values are converted to floating point only for output.
No decimal display rounding or tolerance selects a winner. Each tied window is
reported for each cell, so peak-area fractions can add to more than one.
Empty common cohorts remain unavailable. Neither source-window ranking nor
its midpoint dates an event, establishes historical change within a window,
or measures vegetation accuracy.

In the current source, the 61–64°N band's four-cell weighted mean is highest
in 100–350 BP (39.9303%), although no individual cell peaks in that window.
Three cells, representing about 75.6% of its represented cell area, peak in
0–100 BP. The 64–67°N band has no common eligible cohort across all eight
windows. These are comparisons within the fixed modeled source support.

Run the existing `bijux_pollenomics_dev.landscape_history.landclim` module with
`--repository` and an absent `--output` under the repository's `artifacts/`.
The producer reconciles published source values and quality, checks the peak
cohort against its trajectories, and records its source and calculation hashes.
Source: Fyfe et al. (2021), [PANGAEA 937075](https://doi.pangaea.de/10.1594/PANGAEA.937075), CC BY 4.0.
