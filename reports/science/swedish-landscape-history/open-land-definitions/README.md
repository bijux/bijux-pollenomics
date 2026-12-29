# Published Swedish open-land definitions

[Cover dictionary](cover-dictionary.json) · [Grid-window components](cell-definitions.csv) · [Paired directions](paired-directions.csv) · [Class-balance figure](class-balance.svg) · [Source receipt](receipt.json)

In the LandClim II deposit, the published open-land class (OL) includes Calluna, seven non-cereal herb types and two cereal types. The broader operational non-tree proxy also includes seven other shrub or heath types. The published cereal class (AL) retains rye and other cereal separately. OL minus AL uses the same denominator. Each row preserves the source OL and AL values, the corresponding component sums and the exact printed source residual.

The paired comparison holds cells and windows fixed. It compares 0–100 with 100–350 BP and 100–350 with 350–700 BP, always subtracting the older window from the younger one. The 26 Swedish-centred cells contribute 24 and 25 matched pairs respectively. At grid 1235 the more recent published OL changes by −6.167 percentage points while operational non-tree cover changes by +13.387 points. The other shrub component increases by +19.555 points and explains the contrast between the two definitions to the source arithmetic precision. Grids 831 and 1386 also give different signs in the recent comparison. Grid 1128 gives different signs in the older comparison. The greatest paired difference within the older comparison is 19.397 points at grid 832.

The separate Marquer et al. (2017) calculation follows Table 1 and Figure 3. It adds Calluna, eight non-cereal source columns including three Plantago types, and two cereal columns from the original 25-taxon workbook. Source proportions become percentage points by multiplication by 100. The original source composition residual is visible and the source is never renormalized. The largest absolute residual among the 143 represented Marquer rows is about 0.000171 percentage points.

Six Marquer grid footprints pair with six of the LandClim II cells. The table retains 143 comparable occupied cell-windows, seven unavailable Marquer windows and 500 requests without a matching Marquer footprint. Of twelve jointly supported recent contrasts, grid 1178 has one difference in sign. Its 100–350 minus 350–700 BP comparison is −4.830 points in LandClim II and +4.854 points under the rederived Marquer definition. The source models use different taxon and record populations, so the cross-edition difference does not isolate a definition effect or measure landscape change independently.

The companion table identifies each source row by grid, time window and publication locator. For example, grid 1235 in the youngest window traces to TW1 mean row 331. Grid 1285 in that window retains the original no-pollen status and blank values. A source-reported zero stays numeric. The seven-herb, Calluna, rye and other-cereal dictionary also identifies the ten-group diagnostic used in LandClim II. Applying it to native pollen requires a reviewed native concept and reporting match. This publication supplies no six-profile native diagnostic, new cover reconstruction or Swedish land-area estimate.

LandClim II values come from [Fyfe et al. (2021), PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075). The earlier values come from [Marquer et al. (2017), Quaternary Science Reviews](https://doi.org/10.1016/j.quascirev.2017.07.001), using [PANGAEA 900966](https://doi.org/10.1594/PANGAEA.900966). Both deposits provide [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) terms. These rights cover the supplied modeled values used here.

Run from the repository root with the locked development dependencies. The ordinary verifier reopens both original sources and rebuilds the table, figure, dictionary and receipt before comparing bytes.

```sh
uv run python -m bijux_pollenomics_dev.landscape_history.landclim.open_land_publication \
  --destination artifacts/open-land-definitions
uv run python -m bijux_pollenomics_dev.landscape_history.landclim.open_land_publication \
  --destination reports/science/swedish-landscape-history/open-land-definitions --verify
```

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** Matched LandClim II model cells yield four changes in sign between native OL and operational non-tree cover. Printed Marquer source taxa yield a separate modeled OL definition on six comparable footprints.

**Unsupported claim.** No new Sweden-wide vegetation reconstruction, native pollen fraction, independent accuracy estimate or causal attribution follows from the model contrasts.

**Actual verification performed.** The retained LandClim II means and coordinates were reconciled to original archives and quality. Exact independent rational sums checked all four proxy reversals and the cross-edition example. The reader refused a paired table changed together with its own hash receipt.

**Remaining input or review.** Swedish native classification requires source-specific cereal taxonomy, reporting and denominator decisions. Joint within-edition or cross-edition uncertainty is not identified by these means.

**Cause category.** data|comparability|scientific uncertainty

**Consequence.** Interpret native OL and operational non-tree directions using the published definition and matched support recorded for each contrast.

**Precise next acceptance route.** Link a reviewed native concept and reporting roster to an approved chronology and terrestrial denominator before qualifying any native Swedish OL fraction.

**Negative or refused result.** Blank model support and an unmatched footprint remain explicit absences. A native pollen classification is unavailable.

**Matched denominator.** The LandClim II frame retains 26 cells and 650 windows, with 567 supported. There are 49 eligible within-edition contrast rows and 12 supported cross-edition contrast rows.

Retained evidence: [calculation receipt](receipt.json).
<!-- scientific-verification-and-limits:end -->
