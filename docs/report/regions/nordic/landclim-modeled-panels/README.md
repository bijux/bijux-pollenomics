# LandClim II modeled Nordic panels

The [panel inventory](panels.csv) contains 400 source-window × country × metric rows: four Nordic countries, 25 published PANGAEA 937075 windows, and four separately labeled model metrics. The [receipt](report.json) pins the normalized grid and source classification table by byte count and SHA-256. The producer validates the complete 1,875-row PANGAEA II temporal grid through the production modeled-context manifest before summarizing any row.

ET, ST, and OL are the published evergreen-tree, summer-green-tree, and open-land land-cover types. AL is the published agricultural-land/cereals plant functional type within OL. AL is not a fourth disjoint land-cover category. All values are source-model percentage-cover estimates. A source window is not a physical pollen sample chronology, and none of these values is measured vegetation truth.

Each CSV row gives the number of source grid cells, the high/low/no-pollen quality split, and the minimum and maximum *individual-cell* estimates and source standard errors among high- and low-quality rows. `no_pollen_data` placeholders are excluded from numeric ranges. Blank numeric bounds mean no usable modeled cell. Standard errors are not pooled, converted to confidence intervals, or treated as uncertainty for a country average. The table makes no area-weighted or country-mean estimate.

The 25 windows are discrete published intervals from 11,200–11,700 BP to 0–100 BP. Adjacent windows do not authorize interpolation or propagation. Country groups here use the governed source-grid country labels and the production manifest's country/window quality inventory; they are descriptive model coverage, not a boundary-release decision.

## Jointly attainable modeled maxima

Separate maxima do not necessarily describe a single modeled cell. Among the
99 country-windows with at least two high- or low-quality, positive-mass
cells, 77 do not contain a cell attaining both OL and AL maxima. In Finland at
100–350 BP the marginal maxima are 68.991534% OL and 18.294200% AL; every
single cell falls short of at least one by 18.294200 percentage points. Even
allowing a common-weight mixture, the smallest worst shortfall is 9.969114
points. A mixture of cells 1138 and 1295, with weight 0.455067 on 1138,
attains approximately 59.022420% OL and 8.325086% AL. In Denmark at
1200–1700 BP, cell 824 attains both maxima.

These are exact certificates over the printed source-model values, with
no-pollen and zero-mass rows excluded. Mixtures are an unconstrained
mathematical relaxation, not area-weighted country means or observations.
AL is nested within OL and is not added to it. No standard error or independent
vegetation claim is implied. The separate historical panel CSV and receipt are
unchanged; their independent maxima alone do not encode joint attainability.

## Zero-mass-excluded sensitivity

The historical inventory above includes all high- and low-quality source rows,
including five cell-windows whose 31 source taxon means are all zero. Such a
composition cannot support a cover proportion. The opt-in zero-mass-excluded
sensitivity excludes those five rows as well as the 307 source-declared
no-pollen rows; it retains the original high/low/no-pollen quality counts.
The table below shows modeled open-land minima as percent cover, not
country averages. In each sensitivity output row,
`modeled_count + no_pollen_data_count + invalid_zero_mass_count = cell_count`.

| Country | Source window (BP) | Historical modeled cells | Excluding zero mass | Historical OL minimum | Excluding zero mass OL minimum |
| --- | --- | ---: | ---: | ---: | ---: |
| Sweden | 350–700 | 26 | 25 | 0 | 14.9973251632 |
| Finland | 350–700 | 17 | 16 | 0 | 6.58325920203 |
| Finland | 700–1200 | 17 | 16 | 0 | 2.76102527647 |
| Finland | 5200–5700 | 16 | 15 | 0 | 1.91155767682 |
| Finland | 6200–6700 | 16 | 15 | 0 | 4.95496707378 |

For Sweden at 350–700 BP the minimum source standard error also changes from
0 to 1.73658527635 percentage points. These are ranges of modeled individual
cells, not national means or observations of vegetation.

The sensitivity uses the existing modeled-context publication projection and
keeps valid zeros for individual taxa. Its input hashes and selected producer
and projection source hashes are recorded before and after; individual file
reads and the loaded runtime are not authenticated atomically. Source quality
is not reclassified, SEs are not pooled, and this is not a historical model
replay. Fyfe et al. (2021), [PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075),
CC BY 4.0, provide the modeled data.

With a prepared development environment, run the following from the repository
root to reproduce the sensitivity into a new artifacts directory:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="packages/bijux-pollenomics-dev/src:packages/bijux-pollenomics/src${PYTHONPATH:+:$PYTHONPATH}" \
  python -B -m bijux_pollenomics_dev.source_completion.landclim_modeled_panels \
  --repository . --output artifacts/jobs/landclim-modeled-panels/zero-mass-excluded \
  --exclude-zero-mass
```

## Reproduce

From the repository root, write to a new artifact directory and compare both files to this directory:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m \
  bijux_pollenomics_dev.source_completion.landclim_modeled_panels \
  --repository . --output artifacts/jobs/landclim-modeled-panels/replay
```

The [producer](https://github.com/bijux/bijux-pollenomics/blob/828081f963fa574cd217c8f9c4c2cfcdb9397d52/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/landclim_modeled_panels.py) refuses changed source labels or an incomplete model manifest. The [focused checks](https://github.com/bijux/bijux-pollenomics/blob/828081f963fa574cd217c8f9c4c2cfcdb9397d52/packages/bijux-pollenomics-dev/tests/source_completion/test_landclim_modeled_panels.py) exercise the four-panel inventory, no-pollen denominators, paired standard-error fields, and label drift. Qualified scientific interpretation and comparison to independently measured vegetation are separate decisions.


<!-- scientific-account-route:begin -->
## Scientific verification and limits

Named Nordic source/development wrapper; its own source denominator remains separate from canonical study/account limits.

**Supported claim.** The retained panel inventory summarizes source PANGAEA937075 model quality and individual-cell cover/SE ranges by country and published window, keeping AL within OL rather than a fourth disjoint cover class.

**Unsupported claim.** The table gives no area-weighted country mean, pooled SE/confidence interval, physical sample chronology, independent vegetation truth or authorized temporal interpolation.

**Actual verification performed.** Read this reader's scientific narrative and its retained machine account and checked the physical evidence identity. This qualification reran no producer, predictor, numerical oracle, browser or source-acquisition consumer.

**Remaining input or review.** Source-classification authority, historical input authenticity and any independent vegetation comparison remain separate review decisions.

**Cause category.** Descriptive source-model coverage rather than measured reconstruction validation.

**Consequence.** Blank ranges represent no usable modeled cell; no-pollen placeholders cannot become zero cover or support an ecological absence claim.

**Precise next acceptance route.** Replay the maintained panel consumer against the complete normalized model manifest and source labels, then separately qualify any matched scientific comparison.

**Negative or refused result.** 307 no-pollen cell/window placeholders are excluded from numeric ranges; AL is not summed with its enclosing OL as an independent category.

**Matched denominator.** 400 rows=four countries×25 published windows×four labeled metrics; 1,875 source cell/window rows, 307 no-pollen placeholders; cellwise estimates remain percent cover.

- [Retained qualification evidence: docs/report/regions/nordic/landclim-modeled-panels/report.json](report.json) (SHA-256 `4bb8b1e1bec5a200743c67dc48b8f79c74b48a15fae588f7f21e7cf599343b5c`).

- [Canonical scientific account: reports/science/publication-correspondence.md](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/publication-correspondence.md).

JSON and CSV retain their domain source and numerical manifests; a reading route does not rerun those producers. PDF exports retain their export inventory and source pins and must be regenerated when their canonical account changes.
<!-- scientific-account-route:end -->
