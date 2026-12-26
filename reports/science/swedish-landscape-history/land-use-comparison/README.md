# Swedish pollen and land-use comparison support

The [comparison table](comparison.json) retains all 650 published LandClim grid-window requests and their source-specific reasons. The [native-support receipt](native-window-support.json) records the actual original KK10 pixel-year checks. The [pollen-only paired figure](pollen-pairs.svg) and its [numerical companion](pollen-pairs.csv) show a separate modeled OL result; the matched KK10/HYDE panel is empty. None of these grids is an individual lake reconstruction or a census of Swedish land.

The published frame contains 567 numeric pollen-derived regional estimates, 82 no-data rows and one invalid row. Grid 1336 at 350–700 BP remains invalid. Before spatial checks, 400 numeric pollen rows have all required KK10 **point labels** in their nominal window. Direct inspection of the original native file finds 208 of those candidates contain no missing native pixel-years and 192 contain at least one missing pixel-year. Across all 416 grid/windows with complete labels, including unavailable pollen rows, the corresponding counts are 224 and 192. Missing native cells remain missing; they are not water or zero land use. The 7700–8200 BP window has only 301 native point labels and 0–100 BP has none.

The original source scan checked the locally fingerprinted Kaplan, Jed O.; Krumhardt, Kristen M. (2011), *The KK10 Anthropogenic Land Cover Change scenario for the preindustrial Holocene*, [PANGAEA 871369](https://doi.org/10.1594/PANGAEA.871369), [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/), at every native point label in 26 × 25 requested windows. It verified the native time and spatial axes and read each relevant native 100 × 120 × 120 chunk once per spatial group. The 26 grids occupy three such spatial groups. All 78 retained Nordic snapshot blocks were compared with the full source values; pre/post source-byte hashes agreed. The hash identifies the inspected local bytes and is not a publisher authentication. A point label, even with all pixels finite, is not established as an annual interval mean.

The pollen-derived modeled source is Fyfe, Ralph M.; Githumbi, Esther; Trondmann, Anna-Kari; Mazier, Florence; Nielsen, Anne Birgitte; Poska, Anneli; Sugita, Shinya; Woodbridge, Jessie; LandClimII contributors; and Gaillard, Marie-José (2021), *A full Holocene record of transient gridded vegetation cover in Europe*, [PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Its OL and AL are regional vegetation estimates in percentage cover, not raw pollen counts; AL is a component of OL and is not added a second time. KK10 `land_use` is a modeled fraction of the whole native cell under any land use, not cereal cover or a directly interchangeable vegetation observation. The retained HYDE release, country codes, calendar and use rights remain unresolved, so no HYDE value is admitted here. Exact LandClim–KK10 input ancestry is unresolved; the OpenLand study describes shared REVEALS and standard-KK10 inputs, but this does not establish the native input rows or independent agreement for these sources.

No numerical cross-source difference is currently justified. The retained native datum has not been qualified against the published-grid and administrative CRS, inferred native pixel edges and terrestrial masks remain conditional, and source labels have not been established as window means. The [spatial support account](../spatial-support/README.md) preserves administrative intersection and missing-area checks without labelling fill as water or a polygon as a terrestrial mask. The [temporal support account](../temporal-support/README.md) preserves label, interval and missing-year distinctions. Every comparison row retains the pollen value or its original refusal plus native pixel-year counts and exact reasons the matched result is unavailable.

Before model masks, 25 grids have pollen-only OL values in both 100–350 and 350–700 BP. Their reported younger-minus-older change is **+8.676092 pp** under the existing whole-cell area weighting. These source windows have different durations; the contrast is a comparison of their published modeled means, not an annual time series or land-use effect. The output lists all 25 keys and retains their pollen-only values. Applying the current matched-source requirements loses all 25 keys, so no matched model mean or direction is produced. The nominal 16-window long-series roster contains 21 pollen grids, including 932 and excluding 1128; the equally sized recent fixed roster has the opposite membership. Count equality does not establish shared support. Both rosters and their difference are recorded in the table.

The synthetic controls refuse absent sources, unequal requested windows and different mask identities, reject equal-count substitutions, and keep increases, decreases, ties and missing values distinct under a sign reversal. A grid identity can contribute its declared area once per transition. These checks do not create an empirical three-source comparison, establish independent validation or quantify uncertainty in the historical model.

To reproduce the retained native scan, obtain the exact admitted KK10 file under authorized local access and replace `<path-to-KK10.nc>` below. The optional native reader is required; the full scan reads the 18.56 GB source and checks its hash before and after.

```sh
UV_PROJECT_ENVIRONMENT="$PWD/artifacts/native-env" uv sync --locked \
  --package bijux-pollenomics-dev --extra land-use-netcdf --no-dev --python 3.11
mkdir -p artifacts/native-window-support
PYTHONPATH=packages/bijux-pollenomics-dev/src:packages/bijux-pollenomics/src \
  artifacts/native-env/bin/python -m bijux_pollenomics_dev.source_completion.land_use.native_window_support \
  --repository "$PWD" --source <path-to-KK10.nc> > artifacts/native-window-support/receipt.json
cmp artifacts/native-window-support/receipt.json \
  reports/science/swedish-landscape-history/land-use-comparison/native-window-support.json
PYTHONPATH=packages/bijux-pollenomics-dev/src:packages/bijux-pollenomics/src \
  artifacts/native-env/bin/python -m bijux_pollenomics_dev.source_completion.land_use.comparison \
  --repository "$PWD" --output artifacts/land-use-comparison
```

The `cmp` command must succeed before the second command: the producer consumes the tracked receipt rather than the newly written file. The receipt includes reader versions and owner hashes; differences require investigation rather than silent substitution. The comparison producer reads the retained scan receipt, temporal inventory and recent cohort; it checks their source and loaded calculation-owner identities and refuses mixed-checkout owners. The scan records the actual reader versions and source fingerprint. A hash check does not by itself establish source truth, rights beyond the declared source, an atomic file snapshot or scientific validity.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The published grid-window frame and the retained native KK10 point labels and finite-pixel counts reconcile to the recorded sources; the pollen-only paired summary uses the stated 25 whole-cell weights.

**Unsupported claim.** No common terrestrial, time-interval or scientific estimand has been established for a KK10/HYDE versus pollen comparison, independent validation or national land-use conclusion.

**Actual verification performed.** All requested grid/window keys were reconciled against the admitted native file, retained three-slice snapshots and published pollen statuses; unequal-window, changed-mask, missing-source, direction and duplicate-area controls were exercised.

**Remaining input or review.** Native datum and cell bounds, historical land/water masks, annual interval semantics, HYDE release and permissions, and a justified vegetation-to-land-use mapping remain unresolved. Resolver: source, geometry and scientific-data custodians. Reopen when: the exact source editions and common physical, temporal and scientific support are qualified.

**Cause category.** data|comparability|assumption|access/rights

**Consequence.** Model agreement or disagreement is withheld; the separately defined pollen-only OL contrast does not describe observed cultivation.

**Precise next acceptance route.** Establish permitted HYDE inputs, native coordinate and land-mask custody, interval support and a justified comparison mapping; rerun with the source-specific losses and shared ancestry intact.

**Negative or refused result.** All 650 proposed matched rows remain unavailable, including the 25 pollen-only recent pairs; no missing native value is filled with zero.

**Matched denominator.** Twenty-six published grids by 25 source windows; 400 pollen-numeric complete-label candidates, 208 with complete native pixel-years, and zero admitted multi-source comparisons.

Retained evidence: [comparison table](comparison.json), [native support receipt](native-window-support.json), [pollen-only figure data](pollen-pairs.csv).
<!-- scientific-verification-and-limits:end -->
