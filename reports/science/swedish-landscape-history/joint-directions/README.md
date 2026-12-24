# Paired open-land and cereal directions

The [cell table](joint-directions.csv), [fixed-cohort map](quadrant-map.svg) and [calculation receipt](receipt.json) compare the 0–100 BP and 100–350 BP modeled means on the same Swedish-centred LandClim II cells. The source is Fyfe, Ralph M; Githumbi, Esther; Trondmann, Anna-Kari; Mazier, Florence; Nielsen, Anne Birgitte; Poska, Anneli; Sugita, Shinya; Woodbridge, Jessie; LandClimII contributors; Gaillard, Marie-José (2021), *A full Holocene record of transient gridded vegetation cover in Europe*, [PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). These are derived comparisons of the deposited estimates, not independently observed vegetation.

Changes are younger minus older in percentage points. OL is the published open-land class; AL is its nested agricultural/cereal class. The table retains the two endpoint values, their difference, source quality, complete spherical one-degree cell area, and missing cohort rows with blank estimates. Whole cells include water or land outside Sweden; their weights are not Swedish land-intersection areas. The fixed eight-window, endpoint-pair and both-high cohorts contain 21, 24 and 11 matched cells.

The fixed cohort has 11 OL decreases and ten increases; cereal has 12 decreases, six exact numerical ties and three increases. The derived OL minus AL remainder has nine decreases and twelve increases. Grid 832 increases in OL and decreases in AL; grid 980 changes in the opposite directions. The receipt lists all nine joint-sign combinations, their whole-cell areas, and each latitude band's cells. At 64–67°N the fixed eight-window cohort has no cells. The endpoint cohort separately contains grid 1235, where both components decrease, and grid 1336, where both increase; these pairs do not fill the eight-window gap.

The receipt also gives weighted means, medians and quartiles on each common cohort. Weighted quantiles use the inverse empirical weighted distribution and average adjacent values only when the target falls exactly at a cumulative boundary. A typical represented cell location is not a typical Swedish land location. Overall fixed-cohort modeled OL decreases while its 67–70°N band increases; this aggregation contrast is not a temporal ecological reversal. The receipt identifies all opposing bands without changing weights after observing the result.

Exact input-value signs describe the represented modeled means only. The map also writes the OL and AL signs as text in each cell: `+` increase, `-` decrease, `0` exact tie and `NA` unavailable. A separate 0.001 percentage-point threshold marks small nonzero differences as ambiguous as a sensitivity scenario; it is not an estimate of source precision. Joint endpoint/component uncertainty is unavailable, so neither these signs nor source marginal standard errors establish statistical directions. The table and receipt therefore retain an uncertainty-qualified `unresolved/unresolved` pair for every matched cell, with its own shared-roster margins. The same paired cell weight applies to OL and AL; their residual uses the same endpoint values, preserving the nested component relationship. Negative residual cover is refused.

Concordant and discordant cell clusters use one-degree source-cell centres. Edge adjacency requires a shared edge; corner adjacency additionally admits a shared corner. Only observed cells in the same agreement class connect, so a tie, unavailable cell, island gap or cross-border cell outside this Swedish-centred roster is never used as a bridge. A cluster can include both increases and decreases when their agreement class is the same; the table retains each cell's direction. Isolated cells remain in the receipt. These descriptive clusters are not a spatial significance test.

Generate a new output directory from the retained source with:

```sh
python -m bijux_pollenomics_dev.landscape_history.landclim.joint_directions_publication --repository . --output reports/science/swedish-landscape-history/joint-directions
```

The destination must not already exist. Source and calculation-owner identities are recorded; this does not authenticate transitive runtime dependencies or exclude a source change that is restored between checks. No new pollen model, chronology, source rights decision or independent vegetation validation is implied.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The receipt records paired differences, weighted distributions and modeled-sign memberships on the three declared represented-cell cohorts.

**Unsupported claim.** The comparison does not establish national land coverage, independent vegetation accuracy, causes or statistically resolved temporal directions.

**Actual verification performed.** The retained source and matched cell identities were checked; the fixed-cohort margins, independent endpoint differences and missing-support controls were exercised.

**Remaining input or review.** Joint temporal and component uncertainty and independent matched vegetation observations are unavailable. Resolver: qualified palaeoecology and source-data reviewers. Reopen when: joint uncertainty and support-matched observations are admitted.

**Cause category.** data|comparability|qualified review

**Consequence.** Interpret signs, area weights and clusters only on the declared modeled whole-cell support.

**Precise next acceptance route.** Admit a paired joint uncertainty model and independently reviewed observations on matching space, time and taxonomy.

**Negative or refused result.** Unavailable cohort members retain blank estimates; modeled source zeros do not prove ecological absence.

**Matched denominator.** The fixed, endpoint-pair and both-high cohorts contain 21, 24 and 11 cells, respectively.

Retained evidence: [paired source and calculation receipt](receipt.json).
<!-- scientific-verification-and-limits:end -->
