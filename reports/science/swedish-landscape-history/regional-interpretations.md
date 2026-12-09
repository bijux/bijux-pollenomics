# Comparing modeled change across Swedish latitude bands

From 100–350 to 0–100 BP, native open land (OL) falls in three supported bands and rises at 67–70°N. These are modeled differences, not measurements of vegetation or evidence of a cause. The same eight-window fixed cohort and full-cell area weights are used throughout; the grid IDs below are source keys from [PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075), not Swedish land parcels.

| Latitude | Source grid IDs | OL change (pp) | Within-cell turnover (pp) | Band-mean turnover (pp) | Cancellation (pp) |
| --- | --- | ---: | ---: | ---: | ---: |
| 55–58°N | 779, 829, 830, 831, 832, 878, 880, 882 | -11.316 | 18.549 | 12.600 | 5.948 |
| 58–61°N | 1030, 1031, 927, 929, 980 | -2.277 | 14.838 | 6.751 | 8.086 |
| 61–64°N | 1082, 1128, 1178, 1180 | -1.070 | 12.383 | 10.269 | 2.114 |
| 64–67°N | none | unavailable | unavailable | unavailable | unavailable |
| 67–70°N | 1386, 1387, 1434, 1436 | +3.287 | 7.082 | 2.991 | 4.090 |

OL is the source's native open-land estimate. Turnover instead uses half the sum of absolute changes over five disjoint operational taxon groups; its difference reflects opposing modeled group changes within a band. At 58–61°N, for example, non-cereal herbs show +4.136 pp of positive and 5.558 pp of negative changes, yielding −1.422 pp net. A small net change therefore does not establish small movement in every cell. This is not evidence for a specific conversion between groups. [Directional results and definitions](methods.md#opposing-changes-within-latitude-bands) and [turnover](turnover/README.md) provide the source-bound calculation and exact support.

## Does cereal share tell the same story?

The two columns are percentages **of modeled OL** on the same cells with positive OL: the ratio of weighted AL and OL, and the area-weighted mean of cellwise AL/OL. Each pair is older → younger. No selected cell has zero OL in these windows. Excluded and zero-OL area are reported in the [full cereal table](methods.md#cereal-fraction-of-modeled-open-land).

| Latitude | Ratio of weighted covers (%) | Weighted mean cell fraction (%) |
| --- | --- | --- |
| 55–58°N | 9.966 → 5.947 | 9.702 → 6.429 |
| 58–61°N | 16.867 → 13.898 | 15.808 → 12.832 |
| 61–64°N | 1.375 → 0.702 | 1.905 → 0.711 |
| 64–67°N | unavailable | unavailable |
| 67–70°N | 0.000 → 0.000 | 0.000 → 0.000 |

Both estimands decline in the three supported southern and central bands, but differ numerically. Both are zero in the far-northern pair; this does not establish historical absence of cultivation. Neither ratio measures farming intensity, agricultural cause or total arable area.

## Does the tree interpretation survive classification and uncertainty?

The tree-associated proxy assigns Betula to trees; that assumption is ambiguous. Holding other assignments fixed, including Corylus and Salix in shrubs/heath, a stable Betula fraction per cell gives a 61–64°N tree-change bound of +2.849 to +5.569 pp. Allowing the fraction to vary independently between dates gives −10.258 to +18.676 pp: its sign is then unidentified. At 67–70°N even the stable-fraction bound spans zero (−4.835 to +0.476 pp); the independently varying bound is −33.393 to +29.035 pp. These are classification sensitivities, not probabilities or evidence of dwarf birch. [Methods and regeneration](methods.md#ambiguous-betula-and-tree-associated-change).

Spatial cancellation, classification bounds and source standard-error dependence answer different questions and must not be combined into an uncertainty interval. For the southern OL contrast, marginal source SEs alone permit an outer SD bound of 0–28.418637 pp under arbitrary positive-semidefinite dependence; this is not a confidence interval or an ecological joint law. See [the source-bound uncertainty account](methods.md) for assumptions. The empty 64–67°N fixed cohort remains unavailable even though changing-support results exist elsewhere. Reversing the pair reverses signed changes and leaves turnover magnitudes unchanged. None of these comparisons validates the modeled source against independent vegetation observations.


<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** Fixed-cohort modeled open-land changes and operational group turnover differ across supported Swedish-centred latitude bands for the selected source windows.

**Unsupported claim.** These summaries do not measure vegetation accuracy, specific cover conversions, farming intensity or agricultural causation.

**Actual verification performed.** Displayed native open-land and cereal fractions were checked independently against released archive rows for every supported band; reversed-date group signs, turnover and the empty fixed cohort were checked. Existing directional output was reused after its recorded source and calculation hashes matched the selected checkout.

**Remaining input or review.** Source model assumptions, coarse age windows, mixed-life-form taxa and unknown joint covariance restrict interpretation; matched independent vegetation observations are unavailable. Resolver: qualified palaeoecology and reference-data reviewers. Reopen when: compatible independent observations and a prespecified validation protocol are available.

**Cause category.** assumption|comparability|data|qualified review

**Consequence.** Keep spatial cancellation, Betula classification sensitivity and marginal-SE dependence separate, and leave the 64–67°N fixed cohort unavailable.

**Precise next acceptance route.** Review geographic and taxonomic support, admit matched independent measurements and freeze a separate validation protocol.

**Negative or refused result.** The 64–67°N fixed recent cohort contains no eligible common cells; the northern Betula bounds do not establish a tree-change sign under all considered classifications.

**Matched denominator.** Twenty-one source grids across four supported bands meet the eight-window fixed-cohort rule; the fifth band has no common grid. Cereal fractions use positive modeled OL on those same selected cells.

Retained evidence: [directional, cereal and classification methods](methods.md), [turnover result](turnover/result.json), and [source trajectories](trajectories.csv).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->
