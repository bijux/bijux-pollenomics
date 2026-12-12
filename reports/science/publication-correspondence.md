# Our paper and archive correspondence decision

We asked whether the installed publication calculation, the released author
example and the archived paper product represent the same numerical result.
We compared the exact common window before interpreting any difference. We
found strong Python/R calculation correspondence on the retained example and
a real difference from the archived product. We keep source revision, PFT
meaning and historical input membership open below.

## Numerical result

We [bound the author method and example inputs](publication-correspondence/author-method-profile.md)
to a named source-specific publication profile, including its PPE axis,
site geometry, bins and missing-support differences. That profile does not
admit a historical Nordic core by itself.

We [reexecuted both released author grids](publication-correspondence/author-example-reexecution.md)
with the original R function and current native REVEALS implementation. We
compared the installed Python publication profile with the independent
author-R replay on 14,074 supported mean and standard-error values across the
retained examples. Maximum residuals are about 1.84e-13 for means and
7.16e-14 for standard errors in fractional units, inside our predeclared
tolerances. The installed calculation therefore does not explain the larger
archive differences on the directly matched TW2 window.

We [traced WHH05 from its released raw sample to the 1500 BP author-example
site estimate](publication-correspondence/author-example-site-replay.md): 301
raw grains become 297 prepared grains after four explicit source exclusions.
The 31 means and 31 standard errors agree between the independently executed
author R and native calculation to at most `4.77e-15` and `8.90e-16` in that
window. Across both example grids, 17 sites provide 184 supported site-windows
out of 425 possible. This is a bounded calculation witness; the archive's
historical site inputs and independent vegetation remain unresolved.

On exact 100–350 BP support, we found maximum archived PANGAEA 937075
mean differences from author-R of 9.19787 percentage points in grid 512
and 10.5527 in grid 562. Standard-error gaps are 3.21615 and 4.25814
points. The largest mean discrepancies are Cyperaceae and Calluna vulgaris.
Each vector sums to 100 percent; Python-to-R residuals are near 1e-11
points or smaller. We report product differences, not vegetation accuracy.
We have not established that the archive and 2016 author example used the
same historical source records.

Our [exact-window provenance result](publication-correspondence/published-window-provenance.md)
quantifies the whole 31-taxon modeled-product difference: L1 gaps are
18.481237 and 22.140770 percentage points in grids 512 and 562, equivalent
to total-variation fractions 0.092406 and 0.110704. The two leading taxa
account for 72.9% and 94.0% of those respective L1 gaps. This narrows
the source-revision question without identifying its cause.

We found one exact interval match among 25 time windows: TW2, 100–350 BP.
Most later author windows begin and end 50 years later than the corresponding
PANGAEA windows; TW1 starts at -65 BP in the author axis and 0 BP in the
published label. We restricted direct numerical archive comparison to TW2
and did not shift the other rows retrospectively to make them appear matched.

Our [62-row envelope ledger](../../docs/report/publication-replay/landclim-published-window-uncertainty/taxon-envelopes.csv)
found overlap between all 31 taxon mean ± one-SE envelopes in each grid.
We use that only to describe two reported uncertainty scales. Dependence
between versions and raw-input identity are unknown, so we do not call the
overlap a significance test.

## Historical reproduction boundary

### LOVE/LOVEoptim 2024

We also [checked the nominated LOVE method paper](../../docs/report/method-certification/love-paper-correspondence/README.md)
against the pinned DISQOVER example. All **30** published Table 2 fall-speed,
PPE and PPE-SD values match the packaged example by row position; nine of ten
taxon labels match exactly (`Grasses` versus `Gras` is the exception). The
paper supplies 11 map-unit composition rows, but not the exact eight-site
landscape extraction, pond/ring geometry, simulated pollen or 100 random
realizations needed to recompute Figure 2 RMSE. The later package example has
only one local/regional pollen pair. Its source documentation says BÜK300 for
that example, while the paper says BÜK200 for its simulation. We record the
input-parameter correspondence and leave Figure 2 output reproduction blocked;
we do not transfer its reported 100–500 m behavior to Nordic lakes.

The [paper-result matrix](../../docs/report/pollen-reconstruction/paper-correspondence.csv)
keeps this input match and unavailable output separately from the LandClim
example calculation and archive-product comparison.

### LandClim example and input candidates

We reproduced all 17 example `LRAready` files byte for byte from pinned
raw site files and formatter lookups in the
[released author raw-to-prepared replay](../../docs/report/source-relations/landclim/author-example-taxon-support/README.md):
871 raw sample rows and 15,028 matching prepared cells. We thereby closed
the formatting lineage of the retained two-grid example, including five
`WHH05` headers trimmed by R `read.csv`. We did not authenticate historical
Nordic archive input revisions or turn formatter-filled zeros into observed
taxon absences.

We retained 79 unique Rootsi publication-metadata candidates among 1,128
publication records, but authenticated zero historical primary-input records
and zero reproduction-ready rows. We replayed the exact retained bytes for
all 79 typed workbook candidates. The replay records 7,459 header positions,
5,170 mechanical data rows and the original sample-count claims; 78 claims
agree with row counts, while EKE claims 25 and has 42 mechanical data rows.

### Exhult: three declared presentation headers

The separate [108-row Exhult comparison](source-lineage/exhult-count-correspondence.csv)
pairs the literal numeric `Sample` labels in `rootsi/EXHU.xls` with native
depth labels in Neotoma dataset **53994**, site **28868**, collection unit
**39237**. All 108 workbook rows and 108 native samples have unique matching
numeric anchors. This establishes numerical anchor concordance; the workbook
header does not establish a depth unit or physical-core identity. The separate
Rootsi dependence analysis has its own 79-row population and is outside this
EXHU comparison.

The first, literal-header comparison at source `509280f34` found **zero exact
shared labels**. It retained 4,689 positive workbook cells and 16,911 workbook
zeros without literal-name NISP counterparts, plus 216 duplicate-column cells.
These are not missing native pollen observations: the native source contains
NISP observations, while the workbook includes presentation markup and Swedish
common names. That exploratory negative control remains unchanged.

After inspecting those headers, we declared a separate comparison of exactly
three complete strings. No general markup stripping, common-name mapping,
morphotype alias or biological taxonomy approval is implied.

| Complete workbook header | Exact native label |
| --- | --- |
| `\iBetula\i (björk)` | `Betula` |
| `\iPinus\i (tall)` | `Pinus` |
| `\iAlnus\i (al)` | `Alnus` |

At source `ea73e17645b582d002943d6369d7cd896c596640`, **324 of 324 selected
count pairs agree** across the 108 anchors. There are no selected differences,
absent observations, ambiguous variables or invalid counts. Of the other 199
workbook columns, 197 unique headers are unassessed (21,276 cells); two repeated
`Hystrix` columns remain excluded (216 cells). The row table retains each native
sample ID, both literal anchors, the three-pair agreement count and the two
selected-panel count sums. It omits repeated label lists and does not reproduce
the workbook's full 202-column matrix. All 324 selected pairs are positive;
the paired sums are 48,238 on each side. These are selected grain occurrences,
not 48,238 independent trials or a complete pollen denominator.

The [maintained producer](../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/neotoma/exhult_count_correspondence.py)
was committed before this second run. Its 58 controlled tests retain the 45
literal-profile controls and add 13 exact-header, denominator and ambiguity
checks; configured lint, formatting and strict types pass. Independent code
review approved the bounded profile. The actual run exited zero in **0.910
seconds**, using 149,553,152 bytes maximum sampled RSS and producing 75,311
bytes. An independent standard-library and xlrd check read each original asset
once, without the maintained comparison helpers. It confirms all 108 IDs and
anchors, native chronology metadata, all 324 count pairs and both 48,238 sums,
the full 21,816-cell partition and the initial literal-header status totals.
The independent check exited zero in 0.225 seconds. It shares the workbook
decoder and original inputs; it is neither independent ecological data nor
an independent decoder comparison.

Set `$SOURCE_STORE` to the shared `landclim/rootsi-workbooks` directory:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B -m \
  bijux_pollenomics_dev.source_completion.neotoma.exhult_count_correspondence \
  --repository . --source-store "$SOURCE_STORE" \
  --output artifacts/science/exhult-count-correspondence/reproduction \
  --profile explicit-latin-headers
```

Use an absent output directory; omit `--profile` for the literal-header control.
Both runs use the original 155,136-byte workbook, SHA256
`7448daf13d2b40eab5bf2cacd12a706e9c9a65b830c50bdd6816300fbc54fbe3`, and the
existing 24,477,671-byte Neotoma download `part-008.json`, SHA256
`9cdcb2d394bc8ef23bf2b4b5e3f1f3ae5916aae16db71542c58f4b80a2dd1134`.
The workbook age header remains `Sample age (cal AD/BC)`; native chronology
claims are retained separately, without converting calendars or selecting a
chronology. The post-exposure three-header result does not authenticate the
remaining count panel, formula origin, historical LandClim input, depth units,
physical core, source independence, rights, basin geometry or LRA eligibility.
### Which Rootsi candidates share Neotoma observations?

The [79-row dependence table](source-lineage/rootsi-neotoma-dependence.csv)
joins the existing metadata overlap to five already qualified native count
witnesses. It uses exact workbook member and SHA identities; a matching site
name supplies no edge. All original overlap fields are unchanged. Five rows
carry report-owned Neotoma dataset/site IDs and partial count comparisons;
the other 74 remain unassessed with empty witness fields. Every row retains
its refusal of independent corroboration and physical-core equivalence.

| Workbook | Neotoma dataset / site | Reported equal count pairs | Retained partial or conflicting support |
| --- | --- | ---: | --- |
| ABB | 19913 / 13338 | 2,183 | 4,986 source-absent rows have workbook zeros; zero explicit differences reported. |
| BOKE | 54001 / 28872 | 902 | Two explicit differences, two ambiguous duplicate-label cases, three source-absent positive cells and 1,951 source-absent workbook zeros. |
| BUS | 53995 / 28869 | 1,195 | 2,807 source-absent workbook zeros; duplicated Betula/Pinus columns remain excluded by the native comparison. |
| FLINK | 54024 / 28889 | 270 | Three selected anchor taxa only, with 57 source-absent zeros; the original age-sign discrepancy remains unresolved. |
| STAV | 54003 / 28873 | 940 | 854 source-absent positive cells and 4,520 source-absent zeros; the workbook has no age column. |

Each row has its own reported support and taxon-matching rule. The table's
agreement counts are not interchangeable trial denominators or additional
independent samples. The complete CSV keeps each original count-status
dictionary and scope limits, with an exact source-report or finding pointer.
Missing Neotoma observations are not supplied as zeros. No new EPD accession,
physical-core merge, chronology transfer, historical LandClim input identity,
source permission or scientific alias approval is created by this join.

The [maintained adapter](../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/neotoma/rootsi_dependence.py)
and its opt-in owner were committed at
`cdfa8765c255a716e7695768a1fb95e498284080` before the actual join. Its 28
focused tests cover source integrity, exact identities, admission refusals
and unchanged default outputs. The native join exited zero in **0.112 seconds**
with 84,397 output bytes. The existing overlap CSV and report are byte-identical
to their retained versions. An independent standard-library CSV/JSON check
confirms all 79 original rows and every native ID, sample total and complete
count-status dictionary for the five witnesses. Source and selected original
inputs stayed unchanged; no workbook scan, model fit or chronology calculation
was run. The new 44,784-byte CSV was moved to the maintained location above.

Reproduce from the repository's existing qualified candidate and witness inputs:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B -m \
  bijux_pollenomics_dev.source_completion.rootsi_landclim_overlap \
  --repository . --output artifacts/rootsi-neotoma-dependence \
  --neotoma-dependence
```

Use an absent output directory. The extra CSV is opt-in; the original overlap
products retain their existing contract. These five source-specific witnesses
help prevent circular corroboration. The other 74 candidates still need their
own source evidence, and the original rights, chronology, historical input and
qualified-review requirements remain open.

For EKE, we separately checked the original 27,648-byte workbook against its
retained typed capture: all 1,376 cached cell values and types agree exactly.
After the `Sample` and `Sample age (cal AD/BC)` columns, its 30 feature
columns contain **25 rows with positive values and 17 rows with only zeros**.
The zero-feature rows are source sheet rows 3, 6, 8, 12, 14, 16, 17, 19,
24, 26, 27, 32, 34, 35, 37, 40 and 41; their identifier and age cells do not
authenticate their status as observed pollen samples. Removing these 17 rows from the retained
5,170 mechanical rows gives **5,153**, exactly the 79-workbook metadata
sample-count total. The other 78 workbooks each match their metadata row count; EKE alone
accounts for the difference. This reconciles the numerical totals under the declared
row partition; it does not establish an interpolation procedure or ecological
absence. The expanded census below retains the other workbooks and their unresolved source fields.
Twenty-four of EKE's 25 positive-feature rows contain noninteger values, so
we preserve the decoded numbers rather than round them into admitted grain
counts. Original formula provenance, feature units, taxonomy, selected
chronology and analytical-use rights remain unresolved. The workbook's byte identity remains in the expanded source census linked below.

The [primary Ekenäs source context](../../docs/report/source-relations/rootsi-landclim-overlap/README.md#ekenas-source-context)
now binds the published EKE site label to a bog and a 2016 study-specific
chronology exception. Four bounded publisher captures include the article,
site table/image and 17-page supplement. Their independently checked metadata
supplies neither a sample/core/archive join nor the historical selected age
vector; the 42 mechanical rows and all existing intake refusals remain unchanged.


An earlier cached-cell check at source `98742c4b0` found finite numeric,
nonzero AGE values in all 17 EKE all-zero-feature rows; none had a numeric
zero, blank or null AGE cell. It matched the original identifier/AGE pairs
exactly. The source header remains `Sample age (cal AD/BC)` and workbook
identity is unchanged. Reading these cached cells does not recalculate
formulas, convert calendars or epochs, or authenticate sample membership,
chronology accuracy or analytical-use rights.

The [expanded cached-feature census](publication-correspondence/rootsi-feature-census/report.json)
reads all 79 original workbooks, totaling 4,466,176 bytes, without recalculating
formulas. Source `6bc07eb8e` records the actual command and workbook identities.
The [maintained consumer](../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/rootsi_feature_census.py)
excludes explicitly named sample, depth and age columns; remaining named columns
are unreviewed candidate features, without an authenticated pollen or count unit.
An independent classification using the same xlrd parser checks all 472,460
feature cells, every anomaly row and the EKE controls. This is not an independent
decoder comparison. A [replay correspondence check](../../packages/bijux-pollenomics-dev/tests/essd_reproduction/test_rootsi_census_correspondence.py)
separately compares all 79 retained workbook records and row-level anomaly
identities with a fresh read of the authenticated private roster. This repeat
uses the maintained census and pinned parser; it does not replace the independent
classification or establish the original selection, integer grain counts,
biological identity or release rights. The private-source test runs only when a
local authorized workbook store is explicitly selected.

| Mechanical row disposition | Rows |
| --- | ---: |
| Complete finite nonnegative features, with at least one positive value | 4,820 |
| All candidate feature values are numeric zero | 17 |
| Numeric features containing a negative value | 0 |
| Missing or unsupported feature cells | 32 |
| Feature classification refused because header roles are unresolved | 301 |
| Total mechanical rows | 5,170 |

The [row identity check](../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/rootsi_row_partition.py)
projects the SHA-pinned retained report into workbook, sheet and row identities.
It checks that the saved exclusive anomaly rows are unique, in range and disjoint,
that their complement matches each recorded positive count, and that orthogonal
flags retain their own row identities. Comparing with the pinned report also
refuses a reassignment that preserves every aggregate count. The 301 rows from
three refused-header workbooks remain explicitly unclassified. This projection
depends on the census parser’s contiguous populated-row rule and its recorded
dispositions; it is not an independent interpretation of the workbooks or a
validation of source selection, biological identity or use rights.

The 32 incomplete rows comprise 31 rows with missing feature cells in `DJAK`
and one row with a text-valued feature in `RASH`. `FLINK`, `GIL` and `SIGG`
retain unresolved unlabelled header positions covering 109, 101 and 91 rows;
we do not assign those positions a taxon or metadata role. Of the 4,869
classified rows, 1,024 contain at least one noninteger feature value across
24 workbooks. That flag overlaps the row dispositions and must not be added
to their total. No fractional value is rounded into a grain count, and no
missing cell becomes zero.

Positive-row counts match metadata claims for 74 of the 76 classified
workbooks; `DJAK` and `RASH` remain different because of incomplete cells.
All 17 all-zero rows in the classified workbooks are EKE rows with finite,
nonzero AGE values. Removing 17 from 5,170 still yields the metadata total
5,153, but that arithmetic includes the 32 incomplete and 301 unclassified
rows. It does not establish 5,153 observed pollen samples or their membership
in a historical LandClim input. Literal versus formula origin remains unknown.

We verified the retained candidate file structures, not their membership in
a native LandClim archive or their role as published study inputs. We have
not cleared workbook output for public release or evaluated scientific
acceptance.

Our [independent metadata integrity check](publication-correspondence/landclim-metadata-integrity/README.md)
reconstructed the five governed inventory and refusal outputs and challenged
the old candidate with nine adversarial edits. All five result hashes still
match the current retained product. Its passing verdict supports exact
metadata and refusal integrity only; it does not fill the missing historical
counts, chronologies, rights or publication-specific R execution.
We require the current [reconciliation producer](../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/reconcile.py)
to reject oversized, encrypted, nonregular, duplicate and unsupported archive
members before decompression. Its bounded acceptance gate requires exactly
grids 512 and 562, 9 and 8 named sites, 25 bins, 31 taxa, matching site
counts and passing grid, regional and site comparisons. The
[focused regressions](../../packages/bijux-pollenomics-dev/tests/essd_reproduction/test_reconcile.py)
also refuse an unknown grouped output header rather than silently counting
it as a PFT. The `0 / 1,128` original-input statement remains an absence
within our declared evidence closure, not an exhaustive repository-wide
sample audit.

We [recounted the released estimate archive](publication-correspondence/published-inventory/README.md)
through the current pinned source reader and two independent historical
checks. It contains 10,500 mean/SE grid-window rows and 493,500 paired values;
150 rows have refused coordinates, and three small negative means remain
source values. This establishes modeled-product structure and sign handling,
not original pollen input closure or independent vegetation accuracy.

We have not reconciled the paper's 12-PFT statement, PANGAEA's 11-PFT
description and 13 archived PFT positions. We retained the two public prose
pages in a [source manifest](../../data/landclim/review/provider-description-sources.json)
with their capture date and exact byte identities.
The [publisher's machine-readable Table 1](publication-correspondence/pft-crosswalk/publisher-table-review.md)
lists nine paper TBS taxa and no `ISTS` code. In a separate
[source-bound taxon arithmetic replay](publication-correspondence/pft-crosswalk/README.md),
we found that archived `ISTS` means equal the sum of three published taxon
means (`Corylus.avellana`, `Fraxinus` and `Quercus.deciduous`) in all 10,500
grid/window rows. Archived `TBS` means equal the other six taxa listed under
TBS in the parameter table. The maximum absolute split residual is about
`1.02e-13` percentage points. Our [private author-name review](publication-correspondence/pft-crosswalk/author-name-review/report.json)
supports seven of nine parameter-to-output names by exact author-crosswalk
source names and an eighth, `Castanea sativa`, through the custody-bound
author LUT's `Castanea` mapping. `Quercus deciduous t.` has no exact
source-name row in either author file. We therefore claim version-specific
mean arithmetic and bounded name evidence. We do not claim a biological
definition of `ISTS`, an authenticated archived-release taxon
transformation, an SE aggregation rule or the historical paper's PFT count.
Historical chronology, per-sequence rights, source revisions, basin/profile
semantics and full-paper raw-input closure remain open.

We checked all 10,500 grid/window rows for each observed ET, ST, OL, ISTS
and TBS mean-addend group in our
[archived uncertainty-bound replay](publication-correspondence/pft-crosswalk/uncertainty-bounds/report.json).
Every aggregate SE lies between the lower and upper standard-deviation
bounds implied by its component SEs. There are 7,588 ET,
7,892 ST, 5,921 OL, 7,013 ISTS and 5,859 TBS rows with a nondegenerate
bound and a value strictly inside it. These necessary inequalities are
compatible with some covariance; we did not identify the archived covariance
or replay the paper's delta-method uncertainty.

We then checked whether those groups could share
[one covariance with a constant LCT total](publication-correspondence/pft-crosswalk/README.md#can-the-groups-share-one-closed-total-covariance).
Of 8,031 assessed native rows, 2,420 satisfy that conditional partial-tree
model and 5,611 do not. All assessed rows pass the five local bounds; every
joint failure violates the additional zero-total constraint. We retain
2,467 all-zero rows and two negative-mean refusals separately. Independent
exact covariance calculations confirm the complete population and all
8,080 diagnostics. The source's proportional-unit description and apparent
archive percentage scale remain explicit. This is a covariance-consistency
diagnostic, not a recovered historical covariance or full 31-taxon admission.

We recorded that [the paper's Sect. 3.2](https://essd.copernicus.org/articles/14/1581/2022/)
assigns deciduous Quercus type to TBS while the archive's
`Quercus.deciduous` mean contributes to `ISTS`. We keep this
paper-versus-archive classification difference visible and do not relabel
the output. The paper describes delta-method SE aggregation; we do not
apply the observed mean sum to archived SE columns.

We narrowed this source gap with the
[public author script lineage](publication-correspondence/pft-crosswalk/author-release-lineage.md).
Its 31 taxon header names match the corresponding archived mean header
positions exactly, but the released scripts do not produce the archive's
13 PFT and three LCT columns. We still need an authenticated
archive-producing PFT/LCT transformation to interpret `ISTS`, the Quercus
assignment and aggregated uncertainty.

We need the source owner to identify historical raw sequence revisions and
selected chronologies for one fully specified published row, then confirm
taxon/count and PFT/ISTS transformations. We recorded questions about
matched Swedish cores and basins separately in `swedish-source-questions.csv`.

## Unsent publication source questions

We prepared the following local questions about PANGAEA 937075's June 2021
results and the author examples at `rmfyfe/landclimII` revision
`57ead2e2fcc493d099be4e5a3092fc396e1c3d3a`. We have not sent them.

1. Which source sequence revisions, selected sample ages and chronology
   decisions produced grid 512's published TW2 (100–350 BP) vector? The
   maximum author-R/archive gaps are 9.19787 percentage points for the mean
   and 3.21615 for the standard error, with Cyperaceae the largest mean gap.
   Which input rows and transformation account for them?
2. Which historical revisions and chronology decisions produced grid 562's
   TW2 vector? Its maximum mean and standard-error gaps are 10.5527 and
   4.25814 percentage points, with Calluna vulgaris largest for both.
3. Which boundary convention and chronology definition governs the other
   windows? Only TW2 has an exact interval match among 25 windows. Most later
   author intervals differ by 50 years at both bounds, and TW1 starts at
   −65 BP in the author axis versus 0 BP in the published label.
4. What publication-specific PFT list, `ISTS` definition and transformation
   generated the archive? The paper, deposit description and archived header
   expose 12, 11 and 13 PFT counts or positions respectively. The released
   taxon means show a three-taxon `ISTS` split from the paper's nine-taxon TBS
   group, including deciduous Quercus; its biological classification and
   uncertainty transformation remain unidentified.
5. Which authenticated workbook or archive members and per-sequence analytical
   terms belong to one fully specified published row? The 79 Rootsi metadata
   candidates among 1,128 publication records have verified workbook
   structure but no authenticated historical primary-input membership. The
   answer must bind chronology, taxon/count denominator, basin geometry and
   parameter-profile records for that row.

We matched the Python profile to the independent author-R replay within
the declared numerical tolerances. Our questions target source identity,
chronology and publication transformation, because we did not observe a
Python/R calculation failure on these source cases.

## HYDE modeled context

We retained 84 source-reported cropland quantities for Denmark, Finland,
Norway and Sweden across seven native CE labels and three scenarios in our
[HYDE country result](hyde-cropland-source-account.md). Our
[native grid check](../../docs/report/regions/nordic/hyde-country-cropland/grid-conservation/README.md)
reproduces all 84 country/year/scenario totals at seven selected CE labels
from the release's ISO and cropland ASCII grids. The maximum absolute
difference is about `8.50e-11` km², below our declared `1e-6` km² tolerance.
We claim bounded internal modeled-source correspondence. We have not scored
a HYDE-assisted pollen model or independent vegetation validation. Release
rights, formal CRS and historical time support still need resolution.

## Repository evidence

- Author computation, archive-window differences, interval alignment and uncertainty envelopes: `paper-correspondence.csv`.
- Numerical implementation and comparison code: `packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/`.
- Archived PFT/LCT and ISTS/TBS mean arithmetic: `reports/science/publication-correspondence/pft-crosswalk/`.
- Rootsi source boundary and workbook replay summary: `docs/public/pollenomics-data/sources/landclim.md` and `swedish-source-questions.csv`.
- Independent vegetation review: `docs/public/pollenomics-data/sources/empd2-nfi-review.md` and `nordic-nfi-reference-access.md`.
- HYDE country totals and native grid reconciliation: `docs/report/regions/nordic/hyde-country-cropland/`; source limitations: `docs/public/pollenomics-data/sources/hyde.md`.


<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** Released author examples correspond numerically while exact TW2 archive and PFT differences are retained. A source-bound cached-feature census classifies 76 workbooks and retains three header refusals. Conditional partial-tree covariance consistency separates 2,420 feasible and 5,611 infeasible archived rows. Five authenticated workbook/count witnesses expose partial Rootsi/Neotoma observation dependence within the existing 79-row metadata overlap. Separately, 108 EXHU numeric anchors carry 324 equal NISP pairs under three declared presentation-header mappings. Primary Trondman2016 metadata now identifies Ekenäs/EKE as a bog with modern20m radius and a study-specific rebuilt chronology, without authenticating a Rootsi/native sample or historical-production join.

**Unsupported claim.** Full ESSD paper reproduction, source-causal diagnosis or ecological accuracy.

**Actual verification performed.** Existing author replay, archive-window and PFT ledgers are synthesized. The new 79-workbook cached-feature census returned 0; independent classification checks 472,460 feature cells, every row partition/anomaly index and EKE controls using the same xlrd parser. No model or R replay was performed by this census. The actual joint PFT consumer at dd3766f16 and an independent exact covariance calculation agree on all 10,500 source rows and 8,080 diagnostics; this does not reproduce the historical delta method. The new opt-in dependence join at cdfa8765c exited zero in 0.112 seconds after 28 focused controls. An independent standard-library check confirms all 79 original rows and the five native dataset/site IDs, sample totals and complete count-status dictionaries; original overlap products remain byte-identical. That join ran no workbook scan, fit or date conversion. The separate EXHU profile at ea73e1764 exited zero in 0.910 seconds after 58 controlled tests and independent code review; an independent standard-library/xlrd check confirms all 108 identities and anchors, all 324 positive count pairs, paired sums 48,238 and both profile partitions without the maintained comparison helpers. Its smaller 108-row publication table preserves selected-panel sums without copying the full count matrix. Four new bounded complete primarypublisher captures are retained once at canonical landclim/provider-descriptions/trondman-small-sites/2026-10-27/: articleHTML457476B,Table1HTML219912B,originalTable1GIF165900B and17page supplement2176742B. Independent visual table, literalHTML methods/caption andPDFinventory checks agree EKEbog/20m/90melevation, fourC14+coretop/clam2.1/IntCal09smoothingprofile andsourcewindowroles. Supplement firstpage lists sitesinRUNS1–5; remainingpages are RDA/REVEALSfigures, no figure-value analysis. No rawEKE cells,count/date correction, model/replay or scientificadmission occurs.

**Remaining input or review.** Two-grid example parity is strong, but 1,128 historical inputs, archive PFT/covariance producer, nonmatching windows, source rights and independent ecological comparison remain open. Ekenäs nowhas primarypaper/site/chronologymethodcontext, but originalsampleidentity, historicalselectedages, sourceunits/rights andtheelevationconflictremainopen. Resolver: LandClim paper/archive producer and qualified taxon, chronology and ecology reviewers Reopen when: A versioned historical row and output transform with rights allow source-bound archive replay and separate reference pairing.

**Cause category.** data|algorithm/numerical|comparability|access/rights|qualified review

**Consequence.** Do not infer Python/R failure from archive mismatch or publish private workbook rights by citation.

**Precise next acceptance route.** A versioned historical row and output transform with rights allow source-bound archive replay and separate reference pairing. Then update reports/science/landclim-paper.md.

**Negative or refused result.** Zero authenticated historical primary inputs; TW2 archive gaps and 12/11/13 PFT statements unresolved. Three unlabelled-header refusals retain 301 unclassified rows; 32 classified rows have missing or unsupported features. All 79 independent-corroboration and physical-core-equivalence admissions remain false; 74 lack a selected Neotoma witness in that unchanged table. BOKE differences/ambiguities, FLINK age-sign discrepancy and STAV missing age field remain visible. The initial EXHU literal-header control has zero shared labels because presentation headers differ; it is not absence of native NISP. The later three-header mapping is post-exposure curation and admits no physical core, chronology, rights or LRA input. EKEpaper/LCI elevation90m conflicts with LCII20m; no selectedcorrection. Modern20m bogradius and the2016replacementchronology do not bind Rootsi observations or2021productionages. No Ekenäs archive/core/sample identifier or supplied age/control vector authenticates the intended nativejoin.

**Matched denominator.** 14,074 supported example mean/SE values; 79 Rootsi metadata candidates among 1,128 records, zero reproduction-ready historical rows; 10,500 archived grid/window rows. Census: 5,170 mechanical rows across 79 workbooks; 4,869 rows classified in 76 workbooks, 301 rows unclassified in three. Separate EXHU comparison: 108 numeric anchors, 3 selected of 202 feature columns, 324 matching count pairs; 197 other unique columns and 2 duplicate columns remain excluded. Both selected-panel sums are 48,238 grain occurrences, not independent trials or a complete pollen denominator. Separate dependence join: 79 existing metadata rows, five partial native count witnesses, 74 unassessed rows; witness-specific count panels remain separate.

Retained evidence: [docs/report/pollen-reconstruction/paper-correspondence.csv](../../docs/report/pollen-reconstruction/paper-correspondence.csv), [reports/science/publication-correspondence/pft-crosswalk/README.md](publication-correspondence/pft-crosswalk/README.md), [reports/science/publication-correspondence/rootsi-feature-census/report.json](publication-correspondence/rootsi-feature-census/report.json), [reports/science/publication-correspondence/pft-crosswalk/joint-covariance/report.json](publication-correspondence/pft-crosswalk/joint-covariance/report.json), [reports/science/source-lineage/exhult-count-correspondence.csv](source-lineage/exhult-count-correspondence.csv), [reports/science/source-lineage/rootsi-neotoma-dependence.csv](source-lineage/rootsi-neotoma-dependence.csv).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->
