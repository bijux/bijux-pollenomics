# Published Swedish-centred cell histories

These 26 whole-degree cells derive from the published LandClim II REVEALS dataset, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Each CSV and figure retains 25 native windows with OL and AL in percentage cover, quality, source paths and status. Grid values are modeled regional estimates, not local lake estimates or Swedish land intersections.

Source citation: Fyfe, Ralph M; Githumbi, Esther; Trondmann, Anna-Kari; Mazier, Florence; Nielsen, Anne Birgitte; Poska, Anneli; Sugita, Shinya; Woodbridge, Jessie; LandClimII contributors; Gaillard, Marie-José (2021): A full Holocene record of transient gridded vegetation cover in Europe [dataset]. PANGAEA, [doi:10.1594/PANGAEA.937075](https://doi.org/10.1594/PANGAEA.937075).

The pinned source contains 567 eligible, 82 no-data and one invalid cell-window. Non-estimates are blank and break plotted lines. Grid 1336 at 350–700 BP is invalid. Grids 932 and 1285 have no youngest estimate and therefore no recent paired difference; grid 932 has 24 eligible older windows. The evidence reviewed does not identify the boundaries of a reported 16-window earlier series; its exact membership remains unresolved.

Under the conditional catalogue-label screen described in [#2189](https://github.com/bijux/bijux-pollenomics/issues/2189), 16 of grid 932's eligible windows lie wholly within 100–7700 BP: 100–350, 350–700 and the fourteen consecutive 500-year windows from 700–1200 to 7200–7700 BP. The 7700–8200 window is only partial under that proposed screen; the youngest 0–100 window is outside it and has no pollen estimate here. This is a cross-check under a stated label policy, not evidence that native KK10 annual coverage or the intended historical 16-window subset has been established.

The reviewed source baseline is [repository revision e7a18ef6](https://github.com/bijux/bijux-pollenomics/tree/e7a18ef6ba7ae9ec99e81ef7dce7292acd3079e8). The [source and calculation receipt](receipt.json) records byte identities; later revisions must be checked independently. Each linked CSV includes recent change only when both native endpoints are eligible.

| Grid | History table | Figure |
| --- | --- | --- |
| 779 | [CSV](cells/779/history.csv) | [SVG](cells/779/history.svg) |
| 829 | [CSV](cells/829/history.csv) | [SVG](cells/829/history.svg) |
| 830 | [CSV](cells/830/history.csv) | [SVG](cells/830/history.svg) |
| 831 | [CSV](cells/831/history.csv) | [SVG](cells/831/history.svg) |
| 832 | [CSV](cells/832/history.csv) | [SVG](cells/832/history.svg) |
| 878 | [CSV](cells/878/history.csv) | [SVG](cells/878/history.svg) |
| 880 | [CSV](cells/880/history.csv) | [SVG](cells/880/history.svg) |
| 882 | [CSV](cells/882/history.csv) | [SVG](cells/882/history.svg) |
| 927 | [CSV](cells/927/history.csv) | [SVG](cells/927/history.svg) |
| 929 | [CSV](cells/929/history.csv) | [SVG](cells/929/history.svg) |
| 932 | [CSV](cells/932/history.csv) | [SVG](cells/932/history.svg) |
| 980 | [CSV](cells/980/history.csv) | [SVG](cells/980/history.svg) |
| 1030 | [CSV](cells/1030/history.csv) | [SVG](cells/1030/history.svg) |
| 1031 | [CSV](cells/1031/history.csv) | [SVG](cells/1031/history.svg) |
| 1079 | [CSV](cells/1079/history.csv) | [SVG](cells/1079/history.svg) |
| 1082 | [CSV](cells/1082/history.csv) | [SVG](cells/1082/history.svg) |
| 1128 | [CSV](cells/1128/history.csv) | [SVG](cells/1128/history.svg) |
| 1178 | [CSV](cells/1178/history.csv) | [SVG](cells/1178/history.svg) |
| 1180 | [CSV](cells/1180/history.csv) | [SVG](cells/1180/history.svg) |
| 1235 | [CSV](cells/1235/history.csv) | [SVG](cells/1235/history.svg) |
| 1285 | [CSV](cells/1285/history.csv) | [SVG](cells/1285/history.svg) |
| 1336 | [CSV](cells/1336/history.csv) | [SVG](cells/1336/history.svg) |
| 1386 | [CSV](cells/1386/history.csv) | [SVG](cells/1386/history.svg) |
| 1387 | [CSV](cells/1387/history.csv) | [SVG](cells/1387/history.svg) |
| 1434 | [CSV](cells/1434/history.csv) | [SVG](cells/1434/history.svg) |
| 1436 | [CSV](cells/1436/history.csv) | [SVG](cells/1436/history.svg) |

Reproduce with a fresh destination:

```sh
python -m bijux_pollenomics_dev.landscape_history.landclim.published_cell_history_release --repository . --output reports/science/swedish-landscape-history/cell-histories
```

The command refuses an existing destination and removes its own partial files on handled failures. Sudden interruption can leave a partial directory. Source and direct owner identities are checked before and after, but the process is not an atomic snapshot and does not authenticate all transitive runtime dependencies.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** Each table and chart represents the published modeled OL and AL values or explicit unavailability for one Swedish-centred source cell and window.

**Unsupported claim.** These results are not measurements of local lake vegetation, Swedish land-area totals, source-age certainty or causal ecological changes.

**Actual verification performed.** The source and published rows were reconciled, all 650 keys and status counts checked, and a displayed grid value independently matched against the retained disposition table. Missing windows remain blank.

**Remaining input or review.** Physical within-cell allocation, chronology support, model uncertainty and independent vegetation validation are not resolved. Resolver: qualified palaeoecology and reference-data reviewers. Reopen when: support-matched independent evidence and a prespecified comparison are available.

**Cause category.** comparability|data|qualified review

**Consequence.** Treat every trajectory as conditional on its modeled source window, grid and quality; do not infer local lake cover.

**Precise next acceptance route.** Resolve receptor geometry and source-supported site-window inputs before a local inversion.

**Negative or refused result.** The invalid grid 1336 window and all 82 no-data slots remain unavailable; neither missing value nor a failed model is replaced by zero.

**Matched denominator.** The retained source frame contains 26 grids and 25 windows each; refreshed source editions must establish their own denominators.

Retained evidence: [source receipt](receipt.json).
<!-- scientific-verification-and-limits:end -->
