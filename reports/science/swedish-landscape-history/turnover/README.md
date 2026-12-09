# Modeled land-cover turnover within Swedish latitude bands

A regional average can hide modeled cover changes that point in opposite
directions across cells. For the same cells, the table compares the
area-weighted mean of each cell's change with the change of the area-weighted
band mean, from 100–350 BP to 0–100 BP. Both use half the sum of absolute
percentage-point changes across five disjoint modeled taxon groups.

| Latitude | Fixed cells | Mean within-cell change (pp) | Change of band means (pp) | Difference (pp) |
| --- | ---: | ---: | ---: | ---: |
| 55–58°N | 8 | 18.5486 | 12.6003 | 5.9483 |
| 58–61°N | 5 | 14.8377 | 6.7513 | 8.0864 |
| 61–64°N | 4 | 12.3828 | 10.2690 | 2.1138 |
| 64–67°N | 0 | unavailable | unavailable | unavailable |
| 67–70°N | 4 | 7.0816 | 2.9913 | 4.0903 |

This is a contrast of modeled cover shares, not an estimate of converted
hectares or of transitions between named vegetation groups. The Swedish cohort
selects entire one-degree cells by their centres; full-cell spherical area is
the weight, not the area of Swedish land. A fixed cell must have eligible
published values in every one of the eight windows from 0 to 3200 BP. The
64–67°N band has no such cell. Published REVEALS estimates are not independent
vegetation measurements, and no uncertainty interval is inferred here.

The five disjoint groups and exact grid IDs, area denominators, source hashes
and unrounded values are in [result.json](result.json). The calculation sums
the source's 31 taxon means directly, using the existing study's source and
quality checks and refusal rules. The weighted triangle inequality bounds the
band-mean change by the mean within-cell change. Reversing the dates leaves both
magnitudes unchanged.

Source: Fyfe et al. (2021), [PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075),
CC BY 4.0; Githumbi et al. (2022), [European pollen-based REVEALS land-cover
reconstructions](https://doi.org/10.5194/essd-14-1581-2022). BP is relative to 1950.

Reproduce from the repository root with the installed development package:

```sh
python -m bijux_pollenomics_dev.landscape_history.landclim.turnover --repository . > artifacts/landclim-turnover.json
```

The producer reconciles all selected cell/window records, native estimates,
standard errors and quality against the published archive before computing.
The recorded calculation hashes identify selected imported source files, which
must match the requested checkout; they do not identify every transitive runtime
dependency.
The four supported bands were also independently recomputed from the released
TW1 and TW2 CSV taxon members and the same fixed cohort. The calculation does
not recreate the historical pollen-model execution or its input selection.

## Sensitivity to the latitude-band boundary

The following prespecified comparison translates both edges of the original
[58°, 61°) band. The 100–350 to 0–100 BP windows, five taxon groups, fixed
eight-window eligible cohort and full-cell area weighting remain the same.

![Bar chart of within-minus-between cover change for five latitude shifts](latitude-boundary.svg)

| Shift | Within-cell (pp) | Band mean (pp) | Difference (pp) | Entrants | Leavers |
| --- | ---: | ---: | ---: | --- | --- |
| −0.50° | 18.6552 | 11.5986 | 7.0566 | 878, 880, 882 | 1030, 1031 |
| −0.25° | 14.8377 | 6.7513 | 8.0864 | none | none |
| 0° | 14.8377 | 6.7513 | 8.0864 | none | none |
| +0.25° | 14.8377 | 6.7513 | 8.0864 | none | none |
| +0.50° | 14.8377 | 6.7513 | 8.0864 | none | none |

The source centres near these edges lie at half degrees. On the stated
south-inclusive, north-exclusive convention, −0.50° changes membership;
the other shifts do not. The difference under −0.50° reflects a change in
support and does not establish an ecological gradient. All five variants have
support; an empty fixed cohort would be reported as unavailable. Full-cell area
weights are not Swedish land area. This comparison does not fill the empty
northern band or explain the separate grid-512 discrepancy.

The [source-keyed values](latitude-boundary.json) include each selected cell,
its area weight, source and calculation hashes, and the original comparator.
An independent reconstruction used the deposited taxon CSVs and quality
workbook, with Swedish-centre IDs from the georeferenced inventory. It matched
the membership and both magnitudes for every shift. Reproduce the reader with
`python -m bijux_pollenomics_dev.landscape_history.landclim.latitude_boundary --repository .`.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** Fixed-cohort within-cell and band-mean changes differ for four Swedish-centred latitude bands in the selected published modeled-cover windows.

**Unsupported claim.** The contrast does not measure vegetation accuracy, hectares converted, historical production inputs or specific group-to-group transitions.

**Actual verification performed.** The source inventory and quality were reconciled; an independent calculation from the two released taxon tables matched all four available bands, with opposite-shift, reversal and missing-support tests.

**Remaining input or review.** These estimates inherit the source's model, taxon definitions, age support and grid-centre selection; compatible independent vegetation observations and joint uncertainty remain unavailable. Resolver: qualified palaeoecology and reference-data reviewers. Reopen when: support-matched independent observations and a prespecified protocol are available.

**Cause category.** comparability|data|qualified review

**Consequence.** Keep the empty 64–67°N cohort unavailable and distinguish spatial cancellation from measured land-cover conversion.

**Precise next acceptance route.** Review geographic and taxonomic support, admit compatible independent measurements and freeze a separate validation protocol.

**Negative or refused result.** No fixed recent cohort is available at 64–67°N.

**Matched denominator.** Twenty-one cells in four bands have valid values in all eight recent windows; the fifth band has zero cells.

Retained evidence: [source-bound turnover result](result.json).

<!-- scientific-verification-and-limits:end -->
