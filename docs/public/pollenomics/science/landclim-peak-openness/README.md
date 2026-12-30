---
title: LandClim Peak Openness
audience: reader
type: explanation
status: canonical
owner: bijux-pollenomics-docs
last_reviewed: 2026-12-09
---

# When does modeled openness peak?

For the four fixed LandClim II cells centered at 61–64°N, the regional
area-weighted mean peaks in **100–350 BP**. None of the four individual cells
has its own maximum in that window. Three cells, covering **75.6%** of their
combined represented cell area, peak in **0–100 BP**. The regional curve and
the distribution of individual peak windows answer different questions.

![Two lines over eight categorical source windows. Regional modeled open land peaks at 39.93% in 100–350 BP, while the share of cell area at its own peak is zero there and 75.6% in 0–100 BP.](peak-openness.svg)

The horizontal positions are categorical source windows, which have unequal
durations; connecting lines guide the eye and do not interpolate between
windows. Both series use the same four cells. Open-land cover and the area of
cells at their own peak have different denominators despite sharing a percent
axis. The table gives the underlying values rounded for display.

| Source window (years BP) | Regional modeled open land (%) | Cells at their own peak | Area of cells at their own peak (%) |
| --- | ---: | ---: | ---: |
| 0–100 | 38.86 | 3 | 75.6 |
| 100–350 | 39.93 | 0 | 0.0 |
| 350–700 | 38.23 | 1 | 24.4 |
| 700–1200 | 29.55 | 0 | 0.0 |
| 1200–1700 | 23.24 | 0 | 0.0 |
| 1700–2200 | 24.86 | 0 | 0.0 |
| 2200–2700 | 26.59 | 0 | 0.0 |
| 2700–3200 | 25.37 | 0 | 0.0 |

The [machine-readable values](source-windows.csv) accompany the figure.
The [figure renderer](https://github.com/bijux/bijux-pollenomics/blob/214f2eff56c9182814d724ae4fdfa5da6c39396c/docs/public/pollenomics/science/landclim-peak-openness/render.py)
is available at the revision that introduced the figure. The Swedish landscape-history producer writes
`peak-openness.json` for all five bands and checks its eight-window cohort
against the fixed-support trajectory. Original source decimal tokens determine
cell ties; exact rational arithmetic with the producer's binary64 spherical
area weights determines regional ties. Every tied source window is retained,
so cell-area fractions can sum to more than 100%. The 64–67°N band has no
common eligible cohort over all eight windows and is not filled in.

The source describes modeled REVEALS cover, not a measured vegetation survey.
The youngest window follows the source's coring support; BP uses the 1950
datum. Neither a window nor its midpoint dates a historical event, and the
curve does not establish a cause, accuracy, or national land-area change.

Source: Fyfe et al. (2021), [PANGAEA 937075](https://doi.pangaea.de/10.1594/PANGAEA.937075), CC BY 4.0; methods: Githumbi et al. (2022), [European pollen-based REVEALS land-cover reconstructions](https://doi.org/10.5194/essd-14-1581-2022).
