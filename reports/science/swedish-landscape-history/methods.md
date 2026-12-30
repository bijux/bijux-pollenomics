# Swedish landscape history: methods and scientific qualification

[Return to the main report](README.md).

## Controlled recent comparison

The primary comparison uses the same valid grids in all eight recent windows,
from 2700–3200 BP to 0–100 BP. The following values are percentages of the same
31-taxon modeled-cover denominator. Each arrow goes from **2700–3200 BP →
100–350 BP → 0–100 BP**, not between individual calendar years.

| Latitude band | Common grids | Tree-associated cover (%) | Published open land (%) | Cereal cover (%) |
| --- | ---: | --- | --- | --- |
| 55–58°N | 8 | 48.72 → 33.71 → 46.31 | 31.78 → 60.83 → 49.52 | 0.92 → 6.06 → 2.94 |
| 58–61°N | 5 | 72.18 → 61.51 → 65.94 | 15.95 → 30.17 → 27.89 | 0.19 → 5.09 → 3.88 |
| 61–64°N | 4 | 69.29 → 53.41 → 56.48 | 25.37 → 39.93 → 38.86 | 0.00 → 0.55 → 0.27 |
| 64–67°N | 0 | Not estimated on common support | Not estimated on common support | Not estimated on common support |
| 67–70°N | 4 | 59.83 → 54.73 → 52.50 | 35.06 → 39.55 → 42.84 | 0.00 → 0.00 → 0.00 |

In the two southern bands, open land and cereals both reach their maximum
within this recent comparison in **100–350 BP**. Tree-associated cover then
increases in the youngest window. At 61–64°N, the cereal component is much
smaller. At 67–70°N, changing openness cannot be described as cereal expansion
from these estimates: all eight published cereal means are zero. That is a
model result, not proof of historical absence of cultivation.

The source windows are too broad to locate a particular nineteenth- or
twentieth-century turning point or match the Estonian chronology precisely.
BP uses the conventional 1950 reference; the youngest published “present to
100 BP” window also depends on source coring support. It is not a contemporary
2026 survey. The original Estonian screenshot supplies neither a numerical
comparison table nor authenticated class and uncertainty definitions, so no
quantitative Sweden–Estonia equivalence is claimed.

## Spatial coverage and four/six-band alternatives

[Swedish grid support and five latitude bands](figures/grid-support.png)

The fixed outer extent is **55–70°N**. Five bands use boundaries
55, 58, 61, 64, 67 and 70°N. Four and six bands divide the same extent into
equal latitude widths. Each grid belongs to the band containing its centre;
southern boundaries are included and northern boundaries excluded, except
70°N is included in the last band. Boundaries were fixed before examining
the curves.

The source inventory contains 10,500 published grid-window records. Applying
the existing Nordic bounding box, 55–70°N study extent and strict unique
country-center containment against the receipt-bound Natural Earth 5.1.1
boundaries to the published coordinates recovers the 650 selected grid-windows: 26 centers
in all 25 source windows. The source also contains 150 records for six grid
IDs without usable published coordinates; their country membership cannot be
determined from these records. Other records are retained as outside the
bounding box or study latitude, assigned to another country, or unassigned
under the boundary rule. This check does not infer the location of missing
coordinates or turn whole source cells into Swedish land-area intersections.
The study workflow writes `source-cohort.json` with the source-keyed selection
or exclusion reason, country when assigned, and coordinate-refusal reason for
each published row; selected rows retain their separate quality dispositions.

The 26 source centres range from 55.5 to 68.5°N. Their one-degree cells are
selected by Swedish centre containment, following the existing source
projection. Full cells can cross borders and include water. Weights are their
spherical areas, proportional to the cosine of centre latitude, with Earth
radius 6371.0088 km. These are **means over represented Swedish-centre grid
support**, not total Swedish land-area means. No unsampled areas are filled
or spatially interpolated. Basemap: Natural Earth Admin 0, version 5.1.1,
public domain.

[Four-, five- and six-band comparisons](figures/latitude-band-comparison.png)

The southernmost common-cohort cereal peak stays in 100–350 BP under all
three layouts, but its magnitude changes with the included territory:

| Layout | Southernmost band | Common grids | Peak cereals (%) | Youngest cereals (%) |
| --- | --- | ---: | ---: | ---: |
| Four bands | 55–58.75°N | 10 | 6.46 | 3.55 |
| Five bands | 55–58°N | 8 | 6.06 | 2.94 |
| Six bands | 55–57.5°N | 5 | 6.77 | 3.02 |

These are different geographical populations, not three independent estimates
of an identical region. The heatmap shows the full 25-window available-grid
extension; older trajectories also reflect changes in available grid support.
[PDF](figures/latitude-band-comparison.pdf) ·
[SVG](figures/latitude-band-comparison.svg).

## Coverage and source exceptions

The source contains **650 grid/windows = 26 grids × 25 age windows**, spanning
the published 0–11,700 BP labels: 268 source high-quality, 300 low-quality and
82 no-pollen-data rows. After retaining the source no-data exclusions and
refusing one zero composition, **567 compositions are usable**. Source quality
codes concern basin/site support; they are not counts of independent sites.

Two original-source exceptions are retained explicitly:

- Grid **1336**, **350–700 BP**, is labeled low quality but all 31 taxon means
  are zero. It is refused as `zero_mass`, not interpreted as zero vegetation.
- Grid **927**, **11,200–11,700 BP**, has numeric cover but is labeled no pollen
  data. It remains excluded; the analysis does not override the source flag.

[Valid and high-quality grid counts](figures/coverage.png)

The five-band recent common cohort has **8, 5, 4, 0 and 4 grids**, respectively:
21 grids in total, repeatedly summarized over eight windows. There are
32 defined band/windows and eight missing ones. At 64–67°N, no grid remains
valid in every recent window after the zero-mass refusal. Its available-grid
curve can still be displayed, but cannot replace the missing common cohort.
[All 650 dispositions](cell-dispositions.csv) preserve missing values separately
from true zero component cover.

[Common, available and high-quality support comparisons](figures/support-sensitivity.png)

High-quality-only support is also sparse: it defines 29 of 40 recent five-band
summaries, versus 40/40 available-grid summaries. Restricting quality changes
which places contribute, so differences are not an isolated measurement of
source quality. Area versus equal-grid weighting changes the primary recent
means by at most 0.368 percentage points for tree-associated cover, 0.313 for
published open land and 0.0795 for cereals. This is a weighting diagnostic,
not statistical precision.

The [Holocene extension](figures/holocene-trajectories.pdf) retains all 25
source windows with changing support. There is no artificial 100-year series,
smoothing, nearest-window fallback or truncation of 2700–3200 BP to 3000 BP.

## Figure construction and range interpretation

The open-land/cereal figures use the deposited OL means and the sum of the two
cereal taxa. Green is open land on the left axis (0–100%); orange is cereals
on the right axis (0–25%). Both scales are fixed across all latitude bands.
The cereal limit includes the largest displayed cell maximum, 22.1392%, rather
than scaling to the much smaller regional mean.

Each line is the original area-weighted mean at the midpoint of its whole
source window. Straight joins connect only adjacent available windows as a
visual guide. They create no new estimates, temporal resolution or chronology.
No smoothing is applied; missing windows break both the line and the shaded
polygon. Isolated valid windows retain their mean point and a vertical min–max
range rather than disappearing.

The translucent band spans the minimum and maximum individual grid estimates
on the exact support used for the mean. It describes spatial heterogeneity;
it is not a standard error, confidence interval, prediction interval or
posterior band. True zero and single-grid ranges remain degenerate. Marginal
source SEs are not used to construct these envelopes.

Open land includes cereals. Dual-axis curve crossings and apparent amplitudes
are scale-dependent; the joint view supports comparison of timing, not a claim
of correlation or agricultural causation. Forest versus non-tree cover is shown
[separately](figures/forest-open.pdf) on a shared percentage axis, using the
operational taxon partition below. Non-tree includes shrubs and differs from OL.

## What “forest,” “open” and “cereals” mean here

We use an explicit, exhaustive, disjoint partition of the 31 published taxon
means, whose original spelling remains in [the protocol](protocol.json):

| Operational group | Included source taxa |
| --- | --- |
| Conifers | Abies, Picea, Pinus |
| Broadleaved trees | Alnus, Betula, both Carpinus types, Castanea, Fagus, Fraxinus, both Quercus types, Tilia, Ulmus |
| Shrubs/heath | Buxus, Calluna, Corylus, Ericaceae, Juniperus, Phillyrea, Pistacia, Salix |
| Non-cereal herbs | Amaranthaceae/Chenopodiaceae, Artemisia, Cyperaceae, Filipendula, Plantago, Poaceae, Rumex |
| Cereals | Cerealia-type excluding rye, plus Secale |

“Tree-associated cover” sums the first two groups. It is an operational forest
proxy: pollen types can mix tree and shrub life forms, notably Betula in
northern settings. Classifying Corylus, Salix and the other listed mixed-life-form
taxa as shrubs is an explicit analytical convention, not a botanical admission.

“All non-tree” includes shrubs/heath, non-cereal herbs and cereals. It is not
synonymous with grassland or cleared agricultural land. “Other non-tree” excludes
cereals but still includes shrubs. The unchanged source **OL** contains Calluna,
the seven herb types and both cereal types; the source **AL** equals the two
cereals and is nested inside OL. Published ET+ST includes tall-shrub classes,
so it is not silently relabeled shrub-exclusive forest. The unresolved source
[PFT crosswalk](../publication-correspondence/pft-crosswalk/README.md) remains
separate from this direct-taxon grouping.

Every component uses the same cells and weights. Means are summed directly,
without clipping or renormalization; the largest source 31-taxon closure
residual is 1.90×10⁻¹¹ percentage points. The declared nonnegative analytical
LOVE policy is not applied to these already published REVEALS means. The
cereal/non-tree ratio in the CSV is a ratio of aggregated covers, undefined
at zero denominator; it is not farming intensity or total arable area.

The operational partition is checked against the separately maintained
PANGAEA 937075 source-taxon roster, with each source taxon required exactly
once and the two cereal types kept together. At classification, an independent
exact-rational calculation of the represented binary64 source values checks
the emitted component sums and ratio arithmetic; their total is checked against
the exact source total within half an ulp per rounded component. This check does not validate
the source estimates, the botanical grouping, or a historical land-cover model;
it is not a Lean proof or a cross-edition comparison.

For a matched cell, let `Δₜ` be the younger-minus-older change for taxon `t`
and let each taxon occur in exactly one declared group. The triangle inequality
gives `Σg |Σt∈g Δₜ| ≤ Σt |Δₜ|`. More precisely, write `P_g` for the sum of
positive taxon changes in group `g` and `N_g` for the magnitude of its negative
changes. Then the difference of the two L1 sums is `2 Σg min(P_g,N_g)`.
Equality holds exactly when no group contains both positive and negative taxon
changes; zero changes do not affect that condition. This is cancellation among
taxa within a group, distinct from the cancellation among cells described below.

The [represented-input check](../../../packages/bijux-pollenomics-dev/tests/landscape_history/landclim/test_taxon_contraction.py)
reconciles the 650-record source cohort and the native taxon tokens before
comparing resolutions. For eligible grid 779 from 100–350 to 0–100 BP, the
L1 sums over the 31 binary64 taxon values and five exact grouped changes are
64.321682 and 47.485629 percentage points; within-group cancellation is
8.418027 percentage points. These are rounded summaries of exact rational
arithmetic on represented binary64 inputs. Their signed taxon-change sum is
approximately `4.48 × 10⁻¹³` percentage points and is not normalized away.
The actual classifier emits separately rounded group values; the check bounds
their difference from the exact grouped changes by the corresponding half-ulp
rounding terms. The existing compiled Lean directional checker verifies the
integer-scaled positive/negative identities for each group; it does not prove
source identity, the partition, binary64 rounding or physical vegetation change.

For a separate hypothetical closure question, suppose each component has a
declared exact interval `[lᵢ,uᵢ]` and the components must sum to `T`. With
closed endpoints, joint feasibility requires and is implied by
`Σlᵢ ≤ T ≤ Σuᵢ`. For any group `G`, its sharp lower and upper sums are
`max(ΣG lᵢ, T − Σoutside G uᵢ)` and `min(ΣG uᵢ, T − Σoutside G lᵢ)`.
The [conditional interval calculation](../../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/simplex_intervals.py)
also tracks whether open endpoints attain those bounds, including equality at
the total. A synthetic nearest-even example assigns an exact half-unit tie to
the even bin and excludes it from the adjacent odd bin; it does not assert
that the source used that rule. These intervals and endpoint conventions are
caller assumptions: the source's actual rounding precision and tie rule are
not authenticated, so
no source rounding envelope or closure feasibility is inferred from displayed
digits. Missing axes remain missing, and interval feasibility does not validate
the source grouping or a historical landscape.

## Uncertainty and scientific limits

Marginal source standard errors remain attached to their original cell and
quantity. The CSV retains unpooled OL/AL SE ranges and cellwise spatial ranges.
Those ranges are not regional confidence intervals. Joint taxon, cell and
temporal covariance or compatible draws are unavailable; summing SEs or
assuming independence would not establish the uncertainty of these curves.
A separate source check finds 341/567 usable Swedish rows incompatible with
the necessary ET/ST/OL SE triangle condition for a jointly closed total.
The independently checked mean identities do not resolve that SE issue.

The condition follows under an explicit joint uncertainty model. Suppose the
ET, ST and OL quantities have finite second moments on one common probability
space and their sum is constant almost surely. Subtracting each expectation
gives centered errors `U_ET + U_ST + U_OL = 0` almost surely. Their L² norms
are the respective standard deviations, so `||U_ET||₂ = ||U_ST + U_OL||₂`
and the triangle inequality gives `SD(ET) ≤ SD(ST) + SD(OL)`; the other two
inequalities follow by exchanging components. This argument assumes that the
reported SEs represent those common-model marginal standard deviations.
Source mean closure alone does not establish draw-level closure or a common
covariance law.

The [exact source diagnostic](../../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/pft_covariance/rounding_sensitivity.py)
reconciles eligible cell and window identities with the retained dispositions,
then reads each assessed ET/ST/OL SE as its native decimal token. Its
[compiled Lean envelope check](../../../packages/bijux-pollenomics-dev/tests/essd_reproduction/test_checked_se_triangle.py)
checks the represented lengths and hypothetical epsilon decisions. Lean proves
the finite arithmetic envelope; the centered-error argument above is a
mathematical derivation, not a Lean proof of the L² triangle inequality.
Failing a necessary inequality excludes the stated common-model premises for
those exact lengths; passing it does not recover the source covariance or
establish ecological validity.

A separate sensitivity asks how that necessary condition changes under a
predeclared hypothetical uniform ±epsilon on each recorded standard error,
expressed in percentage points. This is not an estimate of source rounding.
Of 650 cell-windows, 567 are assessed; 82 lack source data and one is invalid.
The entries below count assessed cells still excluded by the triangle, not
cells proven to have a feasible covariance matrix:

| Hypothetical epsilon (percentage points) | Still excluded | Not excluded |
| ---: | ---: | ---: |
| 0 | 341 | 226 |
| 0.0005 | 340 | 227 |
| 0.005 | 339 | 228 |
| 0.05 | 330 | 237 |
| 0.5 | 256 | 311 |

The calculation uses exact source literals and reconciles retained refusal
rows. The current source receipt adds a contributor workbook; the historical
producer pins its earlier receipt and was not replayed. Fyfe et al. (2021),
[PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075), CC BY 4.0, provide
the modeled inputs. With a prepared development environment, run from the
repository root to print the diagnostic as JSON:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="packages/bijux-pollenomics-dev/src:packages/bijux-pollenomics/src${PYTHONPATH:+:$PYTHONPATH}" \
  python -B -m bijux_pollenomics_dev.essd_reproduction.pft_covariance.rounding_sensitivity \
  --repository .
```

Hashes are checked before and after analysis, but do not authenticate each
individual read or the loaded runtime during concurrent changes.

This published-model summary shares pollen lineage with other LandClim
products. It supplies no independent measured-vegetation reference, no local
LOVE admission, no causal attribution of clearance to agriculture, and no
untouched confirmation cohort. Historical maps or modern observations need
matched dates, categories, spatial support, units and permitted use before
accuracy can be measured. Qualified botanical, chronology and scientific
review remain necessary for stronger interpretation.

## Matched-cell sensitivity of the recent change

The table compares 100–350 BP with the youngest 0–100 BP source window.
For each band, the matched change uses only eligible cells present in both
windows; the available change uses each window’s eligible cells. Both use
whole-cell area weights. The sign counts describe individual matched-cell
changes, and the leave-one-out range recalculates the matched change after
omitting each cell in turn. A matched cell is high quality only when both
windows are high quality; all other eligible pairs are counted as low quality.
Changes and ranges are percentage points.

| Latitude | Matched cells (high / low quality) | Measure | Matched change | Available change | Cell signs (− / 0 / +) | Leave-one-out range |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| 55–58°N | 8 (8 / 0) | Open land | −11.32 | −11.32 | 6 / 0 / 2 | −13.83 to −8.99 |
| 55–58°N | 8 (8 / 0) | Cereals | −3.12 | −3.12 | 7 / 0 / 1 | −3.65 to −1.24 |
| 58–61°N | 5 (2 / 3) | Open land | −2.28 | −3.75 | 3 / 0 / 2 | −5.35 to +3.62 |
| 58–61°N | 5 (2 / 3) | Cereals | −1.21 | −0.92 | 3 / 1 / 1 | −1.58 to −0.57 |
| 61–64°N | 5 (0 / 5) | Open land | −3.88 | −3.88 | 2 / 0 / 3 | −6.42 to −0.09 |
| 61–64°N | 5 (0 / 5) | Cereals | −0.36 | −0.36 | 3 / 1 / 1 | −0.51 to −0.17 |
| 64–67°N | 2 (0 / 2) | Open land | +0.01 | −2.71 | 1 / 0 / 1 | −6.17 to +6.68 |
| 64–67°N | 2 (0 / 2) | Cereals | +0.27 | +0.35 | 1 / 0 / 1 | −0.45 to +1.05 |
| 67–70°N | 4 (1 / 3) | Open land | +3.29 | +3.29 | 1 / 0 / 3 | +1.29 to +5.27 |
| 67–70°N | 4 (1 / 3) | Cereals | 0.00 | 0.00 | 0 / 4 / 0 | 0.00 to 0.00 |

At 55–58°N the eight matched cells are also the fixed recent cohort: their
area-weighted open-land means are 60.83% and 49.52%, and cereal means are 6.06%
and 2.94%. Omitting cell 829 changes the cereal decline from 3.12 to 1.24
percentage points; its own modeled change is −16.19 percentage points. At
64–67°N the older available cohort contains cells 1235, 1285 and 1336; the
younger cohort contains only 1235 and 1336. Those two low-quality matched
cells change in opposite directions. Their two-window match does not fill the
missing fixed recent cohort, which requires support in all eight recent windows.
At 61–64°N five cells match the two windows but only four belong to the fixed
recent cohort; the fifth, 1079, is not eligible in every recent window.

For those same eight southern matched cells, the 14-taxon tree-associated
proxy increases from **33.71% to 46.31%** (+12.60 percentage points). The
archive's native evergreen-tree (ET) group increases from **15.58% to
23.36%** (+7.78 points), and its summer-green-tree (ST) group from **23.58%
to 27.12%** (+3.54 points). Published open land decreases from **60.83% to
49.52%** (−11.32 points). ET and ST are source PFT groupings that include tall
shrubs; their sum is not the 14-taxon proxy and neither is a direct measurement
of forest. The proxy uses the listed conifer and broadleaved-tree taxa on the
same 31-taxon denominator. All values use the same whole-cell area weights,
source windows and high-quality cells; they do not estimate national land cover.

The matched-source reader can reproduce these native groups and the proxy:

```sh
PYTHONPATH=packages/bijux-pollenomics-dev/src:packages/bijux-pollenomics/src \
  python3.12 -m bijux_pollenomics_dev.landscape_history.landclim.paired_source_evidence \
  --repository . --tree-class-comparison
```

These are published modeled cover estimates over center-selected whole cells,
not independent vegetation observations or a national land-area census. Cell
signs and leave-one-out ranges describe spatial sensitivity, not confidence
intervals; neighboring cells are not independent observations. The original
source windows are retained and the youngest window is not a contemporary
survey. Source: Fyfe et al. (2021), [PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075),
CC BY 4.0. This calculation uses retained derived inputs; it does not replay
the original archive or historical execution. The existing independent archive
check is historical and was not rerun for this sensitivity.

With a prepared development environment activated, the following command from
the repository root prints the source-pinned diagnostic,
including all four-, five- and six-band results, cell identities, signs and
leave-one-out values. The caller controls where stdout is saved:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="packages/bijux-pollenomics-dev/src:packages/bijux-pollenomics/src${PYTHONPATH:+:$PYTHONPATH}" \
  python -B -m bijux_pollenomics_dev.landscape_history.landclim.paired_sensitivity \
  --repository .
```

The input and calculation hashes are checked before and after calculation;
they do not authenticate every file read or the loaded runtime under concurrent
change.

The same paired calculation can separate rye (`Secale`) from the pooled
non-rye cereal type (`Cerealia.t`). Add `--cereal-components` to the command
above to include those components for all 15 bands. For the same eight southern
cells, rye changes from 4.09% to 1.07% (−3.02 percentage points). Cell 829
changes by −17.00 points; omitting it gives a weighted rye change of −1.01
points. Other cereal changes from 1.97% to 1.87% (−0.10 points), with a
leave-one-out range of −0.30 to +0.18 points. This range changes sign and should
not be read as a consistent decline across cells. The components are nested in
total cereals and remain modeled cover, not independent crop acreage or a
causal attribution. The diagnostic compares each native-variable mean and
standard error to the predecessor-bridged published grid/window records, and
checks source and
calculation hashes before and after reading. This does not bind each read to one
open file, authenticate acquisition, or establish independent scientific
validation. Its lower-level `analyze` function accepts caller-supplied cells;
aggregate cereal checks do not authenticate individual component values. The
northern fixed-cohort gap and all other qualifications above remain unchanged.


## Swedish administrative-polygon weighting sensitivity

The optional `--country-weights` diagnostic keeps the same center-selected
cells and masks, but replaces whole-cell weights with each cell's intersection
with the retained Swedish administrative polygon. For the same eight southern
cells between 100–350 and 0–100 BP, whole-cell versus polygon-represented
changes are −11.32 versus −11.94 percentage points for open land, −3.02 versus
−3.80 for rye, and −0.10 versus −0.01 for the pooled non-rye cereal type.
Cell 832 has approximately 34.35% of its one-degree area represented by that
polygon. The remaining `fixed_recent` gap at 64–67°N is not filled.

This is a sensitivity to the retained Natural Earth 5.1.1 administrative
boundary, not a Swedish land-only mask, a national land-area estimate, or an
independent observation of vegetation. Boundary: Natural Earth Admin 0,
[public domain](https://www.naturalearthdata.com/about/terms-of-use/); modeled
cover: Fyfe et al. (2021), [PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075),
CC BY 4.0. Intersection edges follow the source longitude/latitude coordinate
segments, subdivided to at most 0.005° before spherical area calculation using
a 6,371,008.8 m radius. Polygon parts and holes are retained; no sliver is
removed. The diagnostic checks the boundary, decision ledger and input hashes
before and after analysis, but these checks do not establish an atomic read or
authenticate the loaded binary runtime. It does not replay the raw source or
the historical producer.

With the development `landscape-geometry` extra installed, add
`--country-weights --cereal-components` to the paired diagnostic command above.
Its v3 stdout includes per-cell whole and represented areas, the runtime version
labels, all 15 whole-weighted and represented-area comparisons, and unchanged
cohort identities. The existing default mode does not require the extra.


Run `python -m bijux_pollenomics_dev.landscape_history.landclim.paired_arithmetic
--repository . --country-weights` to verify the paired diagnostic. The verifier
checks both endpoint means, the matched change and each leave-one-grid-out
value with rational arithmetic on the represented covers and weights. The
check requires common grid identities and common weights at both endpoints.
It compares the difference of weighted means with the weighted paired
differences and reports outward decimal bounds in percentage points. For
non-rye cereal in the eight-cell southern cohort, the whole-cell bounds are
[−0.097583030653, −0.097583030652] and the administrative-polygon bounds are
[−0.014639901103, −0.014639901102]. Both signs are determined for the
represented inputs. These bounds cover the arithmetic on the stated weights.
Qualification of the underlying polygon intersections remains separate.

## A northern cross-edition source check

We inspected the 18–19°E, 68–69°N physical cell for two named source
windows. LandClim I identifies it as grid 1434 and records **Open Grass/Herb**
as a fraction of the grid cell; LandClim II's grid 1434 has center 18.5°E,
68.5°N and reports **OL** in percentage-cover units. Multiplying the LandClim I
fractions by 100 gives the following source-label comparison; the LandClim I
values are displayed rounded from the native workbook tokens:

| Source window | LandClim I Open Grass/Herb, mean / SE (%) | LandClim II OL, mean / SE (%) | II minus I means (percentage points) |
| --- | ---: | ---: | ---: |
| 5700–6200 BP | 5.31815 / 8.53791 | 8.17797246222652 / 4.14606241229368 | +2.85982246222652 |
| 2700–3200 BP | 15.0811 / 12.3445 | 21.6964236216535 / 5.72333419413133 | +6.6153236216535 |

These are differences of native labels, **not an admitted harmonized
cross-edition contrast**. The identical printed interval bounds and derived
one-degree footprint do not establish the same contributing samples, endpoint rules,
taxon definitions or reconstruction inputs. On both selected rows each
edition's reported open-category **mean** equals its GL mean, with LSE and AL
means zero; that arithmetic does not authenticate equivalent taxon membership.
LandClim I's GL SEs are 8.78031% and 12.1922%, respectively, and differ from
its Open Grass/Herb SEs in the table; LandClim II's OL and GL SEs coincide on
these rows. We do not infer an SE aggregation rule from the mean identity. The
paper/deposit/archive PFT differences and unresolved `ISTS`/deciduous Quercus
mapping remain in the [PFT crosswalk](../publication-correspondence/pft-crosswalk/README.md).
The marginal SEs do not supply paired cross-edition covariance or a test of
significance. Neither product is an independent vegetation observation.

For LandClim I, the land-cover and PFT mean/SE sheets named for each window
place the selected cell at row 15; their source workbooks are bound by the
inspector described below. At that row the land-cover workbook's `Cell label`
is `NOR 10 (+SWE 1)` and the PFT workbook's is `NOR 10`; both have the
physical cell label `18°E 69°N`. These labels do not establish contributor
identities. For LandClim II, the paired mean/SE members
`TW14` and `TW8` in the [PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075)
archive both place grid 1434 at row 343. LandClim II's archive supplies center
coordinates; its square is a derived footprint, not an archived polygon. The
source inventory checks the archive and receipt before returning the original
tokens. The LandClim I land-cover and PFT workbook SHA-256 values are
`851774cece8fb87928028a0da0e9ab7314ac083fdcca2d1565c00a7aa24d7081`
and `49146055ab0244bb77967304f39161392dbec0b70e7f8ec6f35776b73b4daee8`;
the LandClim II estimate archive is
`c585f0691ad95342b8aba083b90fe91dc398f985b6b7fbc19561299389c4fb86`.
LandClim I is
[PANGAEA 897303](https://doi.org/10.1594/PANGAEA.897303); both deposits are
attributed modeled results under CC BY 4.0, not proof of rights to underlying pollen
inputs. A common cross-edition claim requires a qualified shared taxonomy,
chronology and contributor packet.

## Release-specific evergreen category and native-label calibration

The existing cross-edition reader also exposes each edition's native evergreen
category on its same cell/window union. LandClim I retains `Evergreen Trees`
as a proportion of the grid cell and its separate `TSE` value; this account
does not assert that the latter was included in the former. LandClim II retains
`ET` in percentage cover and its nine represented taxon components. The pinned
2021 grouping certificate identifies `Juniperus` among those components under
the published-row tolerance; it does not authenticate the historical grouping
script or ecological meaning. An explicitly conditional alternative sums the
other eight represented components. Missing constituents stay missing, and no
cross-edition difference for either category is admitted without the shared
source definitions, contributor and denominator packet.

For the 11–12°E, 58–59°N cell at 0–100 BP, LandClim I reports evergreen
cover 0.361315 and `TSE` 0.0190192, both proportions. LandClim II reports
`ET` 30.9546377610984%, including represented Juniperus 2.42350758708362%;
the conditional eight-component sum is 28.5311301740148%. These are modeled
source values on their own native axes, not a harmonized cross-edition change.
The source deposits are [Gaillard (2019), *First pollen-based REVEALS reconstruction of vegetation abundance in Europe*](https://doi.org/10.1594/PANGAEA.897303)
and [Fyfe et al. (2021), *A full Holocene record of transient gridded vegetation cover in Europe*](https://doi.org/10.1594/PANGAEA.937075),
both [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); this does
not establish reuse rights to their underlying pollen records.

A separate diagnostic considers the 19 cells that have eligible paired
native open-label values in all five declared windows. For 2700–3200 BP,
the smallest possible maximum error for a nondecreasing scalar calibration
is approximately **11.651929 percentage points**. For any two input values
$x_i \le x_j$, the maximum error must be at least half of
$y_i-y_j$ when that difference is positive; tied inputs are included. Taking
the running maximum of the lower error intervals attains the largest such
bound, so it is sharp for the represented finite values. The reader returns
an exact rational bound and attaining fitted values for every distinct input.
This describes the native labels only: it does not qualify their taxonomy,
prove that either edition is wrong, or establish an ecological trend.

## Swedish-centre cross-edition source labels

The same source-label comparison can be inspected across the entire retained
Swedish-centre overlap for the five LandClim I windows. The source-bound reader
rebuilds LandClim I's selected workbook cells and reconciles LandClim II's
published archive, means, standard errors and quality records. It joins only
identical derived one-degree footprints and printed window bounds, preserves
unmatched and refused rows, and converts the LandClim I fraction to percent
before subtracting it from the LandClim II OL value. The I label is Open
Grass/Herb; II calls its category OL. Their taxon membership, contributing
samples and endpoint rules remain unverified across editions.

| Window BP | Paired | I only | II only | Median II minus I (pp) | Range (pp) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0–100 | 22 | 1 | 4 | 5.554 | −9.864 to 22.266 |
| 100–350 | 24 | 1 | 2 | 5.815 | −7.602 to 23.062 |
| 350–700 | 24 | 1 | 2 | 5.049 | −18.510 to 23.300 |
| 2700–3200 | 24 | 1 | 2 | 2.789 | −10.982 to 24.390 |
| 5700–6200 | 23 | 1 | 3 | 2.322 | −6.030 to 26.462 |

The reader separately retains six singleton PFT candidates (TBE1, TBE2, IBE,
TSE, TSD and LSE) on the 135-cell/window source union, producing 810
candidate records. It preserves each edition's native means, standard errors,
units, missingness and row status; it emits no candidate cross-edition
differences. For each candidate, the LandClim II PFT and its named taxon have
exactly equal parsed mean and SE values in the 124 eligible II cell/windows.
Five II no-data, one invalid and five II-absent cell/windows remain separately
identified, rather than interpreted as zero or as eligible comparisons.

[Trondman et al. Table 1](https://doi.org/10.1111/gcb.12737) describes the
first edition's PFT members in a nominal 25-taxon panel; the pinned
[LandClim II deposit](https://doi.org/10.1594/PANGAEA.937075) describes 31
nominal taxa. Four candidate names change from a genus in the first table to a
species in the second parameter table. Neither exact labels nor the observed
within-edition arithmetic establish identical pollen concepts or the included
cell/window denominators across editions. All six remain unadmitted until the
producer's mappings and denominator treatment are available and reviewed.
The deposits state CC BY 4.0; this does not grant rights to contributing pollen
records or establish independent ecological validation.

The paired cell set changes between windows. Restricting the same comparison
to cells paired in **all five** windows retains 19 of the 27 cells in the
observed source union, or 95 paired rows. The eight excluded cells and their
unavailable windows are retained by the reader. Cells absent from both
editions are outside this union; the existing II admission permits eligible
high- and low-quality cells. A numerical difference requires eligible records
from both editions; missing and refused records retain their separate source
statuses and reasons in the common-support exclusions. This admission check
does not establish that the editions' categories are harmonized.
Each median is unweighted: sort the eligible cell differences and take the
middle value for an odd count, or the mean of the two middle values for an
even count. Across the five windows, 25 cells have at least one eligible pair;
the 27-cell observed union also includes two cells with no eligible pair in
any of these windows. The [source-cohort check](../../../packages/bijux-pollenomics-dev/tests/landscape_history/landclim/test_edition_median_custody.py)
independently recomputes the intersection, exclusions, unit conversion and
order statistics from the source reader's records. It does not independently
authenticate the source files or harmonize the edition labels.

| Window BP | Median on all available pairs (pp) | Median on the same 19 cells (pp) |
| --- | ---: | ---: |
| 0–100 | 5.554 | 5.322 |
| 100–350 | 5.815 | 6.407 |
| 350–700 | 5.049 | 5.797 |
| 2700–3200 | 2.789 | 2.804 |
| 5700–6200 | 2.322 | 2.322 |

The largest median difference between these two support choices is about
0.75 percentage points. This is a support sensitivity of the displayed
source-label comparison, not a harmonized vegetation change estimate.

Within the 19 complete cells, LandClim II labels ten high quality in all five
windows, eight low quality in all five, and one mixed. Restricting to the ten
always-high cells gives the following descriptive medians:

| Window BP | All 19 complete cells (pp) | Ten always-high cells (pp) |
| --- | ---: | ---: |
| 0–100 | 5.322 | 5.449 |
| 100–350 | 6.407 | 8.856 |
| 350–700 | 5.797 | 7.809 |
| 2700–3200 | 2.804 | 1.490 |
| 5700–6200 | 2.322 | 8.549 |

The oldest-window median changes by about 6.23 percentage points under this
selection. Nine always-high centres lie between 55.5°N and 60.5°N, and one is
at 68.5°N, so geography and the published quality label change together. The
cohorts are not probability samples; this is not an estimate of quality error,
a significance test, or evidence of a harmonized ecological trend. The reader
retains every complete cell's five labels and the incomplete-cell exclusions.

These 117 row differences describe published modeled source labels, not an
admitted harmonized ecological contrast, an estimate of temporal change,
statistical significance, or validation against measured vegetation. The
reader retains the two marginal SEs separately; it does not infer their
covariance. Its footprint is derived from each source's coordinates and the
country label uses the existing centre-selection rule, not a clipped national
land area. Both public datasets are CC BY 4.0: Gaillard (2019),
[PANGAEA 897303](https://doi.org/10.1594/PANGAEA.897303), and Fyfe et al.
(2021), [PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075). The dataset
licenses do not establish rights to underlying pollen inputs.

To reproduce all 135 paired and unmatched source rows, with hashes and native
LandClim I worksheet locators, run from the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=packages/bijux-pollenomics/src:packages/bijux-pollenomics-dev/src \
  python -m bijux_pollenomics_dev.landscape_history.landclim.edition_correspondence \
  --repository . > artifacts/landclim-edition-correspondence.json
```

The recorded source hashes bind bytes read in this run; they do not authenticate
the loaded runtime or establish atomic protection against concurrent changes.

## A Marquer source candidate for the northern cell

We also checked the older [Marquer et al. release](https://doi.org/10.1594/PANGAEA.900966)
against the same 18–19°E, 68–69°N footprint and the same two printed window
bounds. Of its 36 grid cells, 35 have an inferred square under the workbook
geometry rule; only **GC33** has a positive-area overlap with this footprint.
The remaining inferred squares do not overlap. Four of the 35 carry a
longitude-sign conflict in their source metadata. GC17 is not assigned a
square: its metadata points straddle 21°E, so its overlap remains unresolved.

The current PANGAEA 900966 description says the Metadata GPS coordinates
identify grid-cell northwest corners. In the pinned workbook, however, those
columns are labeled Site Name, Lat. and Long.: GC33 has four named rows but
three distinct coordinate pairs, and the two GC17 rows lie on opposite sides
of 21°E. Those statements do not resolve to one repeated northwest corner per
grid. We retain the source discrepancy; neither the coordinate meaning nor
an authoritative polygon follows from choosing one interpretation. The linked
deposit page is live and was not captured as an immutable version.
The inferred GC33 square is based on four metadata points, not an authoritative
published polygon.

The pinned workbook's `Metadata` row 84 names `GC-17`, `Nida-27` and
coordinates `55.17.39N, 20.59.53E`; the next row names `Juodkranté-29`
and `55.33.35N, 21.07.26E` but leaves its cell label blank. The maintained
inventory groups that row with GC17 by carrying the previous label forward;
the blank itself does not independently establish membership. Under that
same grouping rule, 28 of 36 cell groups have multiple coordinate-bearing
rows, and all 28 contain more than one literal coordinate pair. For example,
GC33 has four such rows and three distinct pairs. This is a check of workbook
representation, not an independent site-to-cell assignment.

The [PANGAEA 900966 description](https://doi.org/10.1594/PANGAEA.900966),
inspected on 20 December 2026, describes 36 one-degree cells and calls the
metadata coordinates northwest corners. A coauthored [2018 synthesis,
Figure 1](https://doi.org/10.22498/pages.26.1.12) shows their approximate
locations on a map. Neither the inspected deposit description nor that figure
provides a machine-readable GC17 polygon, an explicit CRS, or an independent
assignment of these two rows. An edition-bound grid definition or georeferenced
boundary and source-qualified site-to-cell crosswalk are still needed. The
workbook's CC BY 4.0 status does not establish the contributing pollen data's
reuse rights. GC17 remains nonspatial; no boundary or cross-release match is
assigned from the map or coordinate strings.

A separate numerical screen offers a **candidate**, not a boundary, for GC17.
In the retained [Marquer et al. 2019 deposit](https://doi.org/10.1594/PANGAEA.900966),
rows GC17-8 and GC17-14 match six singleton taxon means—Picea, Abies,
Pinus, Juniperus, Salix and Calluna—to the corresponding singleton plant
functional types defined in [Trondman et al., Table 1](https://doi.org/10.1111/gcb.12737),
at row 130 (LCGRID_ID 787) of [Gaillard 2019](https://doi.org/10.1594/PANGAEA.897303)
for 2700–3200 and 5700–6200 BP. Among 211 and 205 rows, respectively,
with a numeric grid ID and all six means, row 130 is the sole exact
six-value match in each window. For Picea, the matching means are 0.119666
and 0.0461358; the respective Marquer versus Gaillard standard errors are
0.0324069 versus 0.0329741 and 0.0162354 versus 0.0164088. Values are
fractions on their native axes. The SE disagreement prevents treating the
products as identical; numerical matches do not authenticate an identifier
crosswalk or locate GC17. Both deposits state CC BY 4.0; their licenses do
not establish rights to the contributing pollen inputs.

For the northern GC33 comparison, Marquer and LandClim II both use the label
**Pinus**, but the common label alone
does not establish the same taxon definition. Their native mean and standard
error values are shown side by side below in percent; Marquer's workbook
fractions were multiplied by 100 and rounded for display. These are source
values, not a joined estimate or a test of a difference.

| Printed window bounds | Marquer GC33 Pinus, mean / SE (%) | LandClim II grid 1434 Pinus, mean / SE (%) |
| --- | ---: | ---: |
| 5700–6200 BP | 44.8001 / 14.7195 | 53.789320399723 / 8.21766816171054 |
| 2700–3200 BP | 22.8437 / 9.67748 | 28.3046525529592 / 8.17140871943067 |

Marquer's `GC33-14` and `GC33-8` records occur at rows 815 and 809 in
both `REVEALS 36GCs` and `SE_REVEALS 36GCs`; the workbook SHA-256 is
`d3076ebfc87a9a8f4bfa08698e49e95bf7c307a89990d1825f1d1ccddf719a05`.
The LandClim II archive identity and row 343 are given above. The Marquer
deposit is attributed under CC BY 4.0; this does not establish rights to its
underlying pollen inputs.

The inventory can also return the workbook's original numeric strings and
1-based column positions. For example, from the repository root with the host
package installed:

```sh
python - <<'PYCODE'
from pathlib import Path
from bijux_pollenomics.collection.sources.landclim.time_windows.marquer_inventory import inventory_marquer_workbook

source = Path("data/landclim/raw/marquer_2017_reveals_taxa_grid_cells.xlsx")
rows = inventory_marquer_workbook(source, source_literals=True)["records"]
for row in rows:
    if row["record_id"] in {"GC33-14", "GC33-8"}:
        print(row["record_id"], row["mean_locator"],
              row["source_literals"]["means"]["Pinus"], row["error_locator"],
              row["source_literals"]["standard_errors"]["Pinus"])
PYCODE
```

The strings preserve the workbook's stored representation; they do not imply
additional measurement precision. Unavailable cells remain absent.

This candidate fails the common-support join: the Marquer footprint is
inferred, and matching labels and printed bounds do not authenticate taxon
definitions, endpoint rules, chronology or contributor membership. All 54
Marquer site rows in the [normalized sequence data](../../../data/landclim/normalized/nordic_pollen_site_sequences.csv)
have unresolved temporal support; the grid's
window label does not assign their sample ages. Marginal SEs do not provide
cross-product covariance. Neither a reversal of the preceding open-land
comparison nor independent vegetation accuracy follows from these rows.

## Source, verification and reproduction

Data: **Fyfe, R. M., et al. (2021), A full Holocene record of transient gridded
vegetation cover in Europe**, [PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075),
CC BY 4.0. Method/source description: **Githumbi, E., et al. (2022)**,
[European pollen-based REVEALS land-cover reconstructions for the Holocene](https://doi.org/10.5194/essd-14-1581-2022),
*ESSD* 14, 1581–1619. Estimates, taxonomy and source parameters remain those of
this published release; the separate 2020 PPE reference was not substituted.

The [result](result.json) binds seven source inputs and eight calculation
modules at source commit `b768c7b1204c2dd43b2c88e69d47ce2b61f662b8`.
The full calculation produced 2,250 layout/window/policy/weighting summaries,
including explicit empty-policy rows. [All derived means, ranges, identities,
coverage and denominators](trajectories.csv) are retained. Installed editable
version labels predate the study; exact committed module bytes identify the run.

For the selected dataset, the current aggregator refuses two grid IDs with the
same represented one-degree center in one window, while retaining the same cell
across different windows. This is an exact center check, not cross-edition or
fuzzy geometry matching. For directly aggregated metrics it also preserves a
constant represented cell value exactly instead of re-rounding it through
weighted multiplication and division; cereal share remains a ratio computed
from aggregated components. A source-selected
comparison with the retained trajectory finds 125 changed singleton mean
fields among 2,250 rows, each now equal to its saved minimum and maximum; the
largest absolute change is `2e-14` percentage points. All other trajectory
fields match. This is a rounding correction, not a new vegetation result.
The linked trajectory and independent check remain the historical artifacts
of their recorded execution, not a claim that their bytes were regenerated
or that the earlier independent check verified the new producer.

An [independent original-archive check](independent-check.json) parses the native
ZIP CSVs and quality-workbook XML, uses separately stated taxonomy, Decimal
sums and sine-boundary cell areas, and verifies all 650 native rows and all
2,250 JSON/CSV summaries. Maximum percentage/coordinate discrepancy is
1.79×10⁻¹⁴; maximum area difference is 1.52×10⁻¹⁰ km². Twenty new focused tests
and 131 existing LandClim tests pass, as do configured style, formatting and
strict typing of 12 calculation/test files. Computational review is not
qualified ecological acceptance. Earlier observer interface/parser refusals
are preserved separately from the successful check; they did not require a
producer or source change.

From the repository root, prepare the standard locked development environment
and choose absent artifact destinations. The interpreter can be overridden
with another prepared development environment:

```sh
make root-check-env
BIJUX_SCIENCE_PYTHON=artifacts/root/check-venv/bin/python
PYTHONDONTWRITEBYTECODE=1 "$BIJUX_SCIENCE_PYTHON" -B -m \
  bijux_pollenomics_dev.landscape_history.landclim \
  --repository . --output artifacts/swedish-landscape-replay
cmp artifacts/swedish-landscape-replay/trajectories.csv \
  reports/science/swedish-landscape-history/trajectories.csv
cmp artifacts/swedish-landscape-replay/protocol.json \
  reports/science/swedish-landscape-history/protocol.json
```

The scientific renderer is [render.py](render.py). For the retained exports,
use Python 3.11, Matplotlib 3.11.2 and NumPy 2.4.6 in an artifact-owned environment:

```sh
python3.11 -m venv artifacts/swedish-landscape-render
artifacts/swedish-landscape-render/bin/python -m pip install \
  'matplotlib==3.11.2' 'numpy==2.4.6'
MPLCONFIGDIR="$PWD/artifacts/swedish-landscape-matplotlib" \
  artifacts/swedish-landscape-render/bin/python \
  reports/science/swedish-landscape-history/render.py \
  --study artifacts/swedish-landscape-replay --repository . \
  --output artifacts/swedish-landscape-figures
```

All twelve figures are available as PNG, editable SVG and PDF. Rendered labels,
scales, gaps and figure integrity were inspected. This first Swedish study is
complete within its published-model scope; independent historical/modern
validation and a fresh source-qualified Swedish LRA study remain separate.


## Supported crop components and open-land context

The [paired source-cell table](paired-source-cells.csv) exposes the eight
55–58°N grids in both 100–350 BP and 0–100 BP. It retains the published OL,
AL, Secale and Cerealia.t tokens and their source standard errors, with archive
member and row, workbook quality cell, whole-cell area and the matched area
denominator. All 16 rows have high source quality. The area-weighted younger
minus older changes are −11.316 percentage points for OL, −3.118 for AL,
−3.020 for Secale and −0.098 for Cerealia.t; six, seven, six and four of
the eight individual grids respectively decline. The other four non-rye
grids increase, so its small aggregate change does not imply a uniform trend.
These are published modeled cover percentages, not measured vegetation; the
source cell SEs cannot identify an exact paired aggregate SD without
covariance. The no-data and zero-mass exceptions described above remain
excluded. Full-cell weights do not turn this cohort into a national mean.

For that fixed eight-cell cohort and the single native OL contrast from
100–350 to 0–100 BP, treating the 16 reported marginal SEs as exact marginal
SDs gives outer bounds of **0.000000–28.418637 percentage points** for the SD
of the area-weighted younger-minus-older difference, whose point value is
−11.316 percentage points. The older and younger cellwise spatial ranges are
33.838–83.688% and 26.188–89.838%, respectively; they describe spatial spread,
not uncertainty of the difference. For absolute coefficient-times-SE terms,
the upper bound is their sum and the lower is the greater of zero and twice
their largest value minus their sum. The bounds allow any positive-semidefinite
correlation matrix and use exact source tokens with outward display rounding.
They are moment bounds, not a confidence interval, an independence assumption,
an ecological joint law, or a correction to the published univariate SEs.
The reviewer evidence packet provides the source-keyed verifier and retains
the data attribution.

The bound follows from a centered-vector model. For finite-second-moment
variables `Xᵢ` and fixed contrast coefficients `cᵢ`, let
`Yᵢ = cᵢ(Xᵢ − E[Xᵢ])` and `ℓᵢ = |cᵢ| SD(Xᵢ) = ||Yᵢ||₂`. The contrast SD
is `||ΣYᵢ||₂`. The triangle inequality gives `||ΣYᵢ||₂ ≤ Σℓᵢ`.
For each `j`, the reverse triangle inequality gives
`||ΣYᵢ||₂ ≥ ℓⱼ − Σᵢ≠ⱼℓᵢ`; combining these and nonnegativity yields
`max(0, 2 maxᵢ ℓᵢ − Σℓᵢ)`. A positive-semidefinite covariance admits a
Gram-vector representation, so the same necessary inequalities apply to
that model. The argument does not assert that every endpoint is attainable
under a particular finite sample dimension or other unstated constraints.

An [independent source-keyed check](../../../packages/bijux-pollenomics-dev/tests/reader_reports/test_landclim_contrast_vectors.py)
reconstructs the sixteen signed area coefficients from the retained eight
matched grid identities and exact weight tokens, verifies the reported outward
six-decimal endpoints, and exercises aligned and cancelling centered vectors.
This validates the conditional calculation, not the individual source SEs or
an empirical covariance matrix.

For the same eight source-matched cells, an unweighted median of the individual
younger-minus-older cell changes gives a different summary from the whole-cell
area-weighted mean. With eight cells, the median is the midpoint of the fourth
and fifth sorted changes; it is not an area-weighted national change.

| Source measure | Median cell change (percentage points) | Area-weighted mean change (percentage points) |
| --- | ---: | ---: |
| Open land | −11.363 | −11.316 |
| Total cereals | −1.300 | −3.118 |
| Rye | −0.749 | −3.020 |
| Non-rye cereal type | +0.106 | −0.098 |

The non-rye sign differs between these estimators, consistent with the four
decreasing and four increasing cells and the leave-one-out range above. This
is another sensitivity of the same exposed modeled cells, not independent
confirmation, a confidence interval or observed crop area. The cereal and rye
medians are smaller declines in magnitude than their weighted means; their
estimands should not be interchanged.

With the project dependencies and retained source inputs available, reproduce
and compare the table from a complete checkout using:

```sh
PYTHONPATH=packages/bijux-pollenomics-dev/src:packages/bijux-pollenomics/src \
  python -m bijux_pollenomics_dev.landscape_history.landclim.paired_source_evidence \
  --repository . > artifacts/paired-source-cells.csv
cmp artifacts/paired-source-cells.csv \
  reports/science/swedish-landscape-history/paired-source-cells.csv
```

To print the median and weighted mean as JSON, run the opt-in path separately:

```sh
PYTHONPATH=packages/bijux-pollenomics-dev/src:packages/bijux-pollenomics/src \
  python -m bijux_pollenomics_dev.landscape_history.landclim.paired_source_evidence \
  --repository . --median-cell-change
```

It reuses the archive and quality checks. The original CSV output remains
available without the flag.

The reader checks the archive and quality-workbook identities, physical cells,
source tokens and matched aggregate against the existing diagnostic. The
published LandClim II dataset is CC BY 4.0; that license does not establish
rights to underlying pollen inputs.

The [agricultural indicator account](agricultural-indicators/README.md) adds
rye, non-rye cereal type, ribwort plantain type and seven-herb summaries on the
exact parent masks and weights. Its source revision and verification are
separate from the original calculation epoch above. Plantain overlaps the
seven-herb group; none of these pairs is an independent agricultural reference.
The source paper distinguishes cereal type excluding rye from rye; separate
wheat, barley, oat, flax, hemp and buckwheat curves are unavailable.


The LandClim I value-lineage inspector reads Gaillard's (2019)
[PANGAEA 897303](https://doi.org/10.1594/PANGAEA.897303) dataset (CC BY 4.0)
workbooks through the existing Nordic cell extractor and prints the paired
mean and standard-error sheet, row and variable-column locators for a selected
physical cell and window. For example, from a complete repository checkout
with the project dependencies installed in the active Python environment:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=packages/bijux-pollenomics/src \
  python -m bijux_pollenomics.collection.sources.landclim.time_windows.value_lineage \
  --repository . --physical-cell '18.000000,68.000000,19.000000,69.000000' \
  --source-grid-id 1434 --window '0-100 BP'
```

The example joins row 15 of each 0–100 BP mean and SE sheet in the land-cover
and plant-functional-type workbooks. It reports modeled source values and the
existing Nordic selection, not an authoritative country assignment. The two
workbook and two extractor-file hashes are checked, but separate reads do not
provide an atomic source snapshot or authenticate the loaded runtime and other
dependencies. The dataset license does not establish rights to underlying
pollen inputs. The command prints JSON to standard output and does not modify
retained maps, reports or source files.

Add `--source-literals` to include the original workbook cell text alongside
the existing numeric values for both means and standard errors. The inspector
checks that each literal converts to its selected numeric value and rechecks
both workbook hashes. For example, the 0–100 BP summergreen-tree mean is stored
as `0.68131799999999998`, while its binary64 value is printed as `0.681318`.
The literal records source representation; it does not add measurement
precision or change the default output.

The retained Swedish fieldwork synthesis counts SEAD chronology features under
a closed numeric overlap rule. An opt-in sensitivity joins those exact legacy
feature IDs to the bounded SEAD chronology policy and separates eligible
interior overlaps, eligible boundary-only contacts and held legacy-anchor
overlaps. A held anchor explains a legacy count; it does not place an unknown
one-sided date in a window. Held spatial counts include only groups represented
in the retained numeric feature layer, not every SEAD chronology claim. Site
counts in the categories can overlap.

With the project dependencies installed in the active Python environment, a
complete checkout and the exact historical SEAD country-boundary authority:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=packages/bijux-pollenomics/src \
  python -m bijux_pollenomics.analysis.fieldwork.land_use.bounded_sead \
  --repository . --historical-boundary-root "$BIJUX_SEAD_HISTORICAL_BOUNDARIES"
```

The current source replay can refuse if later chronology projections differ
from the historical product. To run the retained comparison, add
`--retained-bounded-product "$BIJUX_SEAD_RETAINED_BOUNDED_PRODUCT"` with an
authorized copy of the canonical bounded-v2 bundle. The expected SHA-256 is
`8e4092a235d79930af122638c6a3d3766d7028243e474e972431e2e5fdaad9c6`.
The historical producer at
[PR #715](https://github.com/bijux/bijux-pollenomics/pull/715)
reconstructed those bytes from the admitted acquisition. The comparison
validates the supplied bundle and its source epoch against the same exact
inputs and reports `retained_pinned_product` as its origin.

The command prints JSON and does not publish a new fieldwork report. It checks
the retained source identities before and after calculation and validates the
admitted acquisition and bounded claim product. Those checks are not an atomic
multi-file snapshot, a producer-code receipt or proof of the loaded runtime.
Endpoint inclusion and unknown one-sided chronology are not inferred.
The derived archaeology context does not grant source-use rights, establish
independent ecological validation or admit events.


[Compare the fixed-pair regional interpretations](regional-interpretations.md), including the distinct cereal, classification and uncertainty limits.

## Cereal fraction of modeled open land

These two descriptive fractions use the same fixed recent cohort, restricted to cells whose published open-land estimate OL is strictly positive. The first is `100 × Σ(area × AL) / Σ(area × OL)`; the second is `100 × Σ(area × AL / OL) / Σ(area)`. Both are percentages of **modeled open land**, not percentage points of total cover, farming intensity, or total arable land. AL is the published cereal-associated class. The area is the full one-degree grid-cell area, not a Swedish-polygon intersection. Missing fixed cohorts remain unavailable; zero OL is excluded from both denominators and reported separately. Excluded area is the rest of the band’s source-grid area outside the fixed cohort.

The calculation accumulates ratios over the represented inputs exactly before
rounding the percentages to binary64. It refuses a positive result or total area
that cannot be represented. This does not bound source or geometric-area error.

For each included cell let `a > 0` be its full-cell area, `o > 0` its
modeled OL, and `c` its modeled AL. Set `r = c/o`, `A = Σa` and
`O = Σ(a × o)`. The first fraction before multiplication by 100 is
`Σ(a × c)/O = Σ((a × o)/O × r)`: the individual ratios are weighted
by area **and** modeled open land. The second uses weights `a/A`. Both
weight sets are positive and sum to one. With the admission premise
`0 ≤ c ≤ o`, both fractions therefore lie between zero and one; those
bounds do not establish that the source model is accurate.

The difference has the exact identity
`first − second = Covₐ(o, r) / Eₐ(o)`, where both the covariance and the
expectation use normalized area weights. This follows by expanding
`Covₐ(o, r) = Eₐ(o × r) − Eₐ(o)Eₐ(r)` and using `o × r = c`.
For the eight retained 55–58°N cells, the covariance is positive in
100–350 BP and negative in 0–100 BP, consistent with the ordering in
the table. These are associations among modeled values on the fixed cohort,
not causal or agricultural productivity claims. Relative change expressed as
a percent is distinct from the difference in percentage points between rows.
The [exact-rational source check](../../../packages/bijux-pollenomics-dev/tests/landscape_history/landclim/test_cereal_share_identity.py)
uses the represented inputs and does not bound source or geometric-area error.

The values derive from the published Fyfe et al. (2021), [PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075) deposit, CC BY 4.0, after reconciling the source grid, estimates and quality with the retained study inputs. This license does not establish rights to underlying pollen records. These are modeled values, not measured vegetation, land conversions, or an independent validation.

| Latitude | Window BP | Fixed cells with OL > 0 | Ratio of weighted covers (%) | Area-weighted cell fractions (%) | Excluded area (km²) | Zero-OL area (km²) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 55–58°N | 2700-3200 BP | 8 | 2.8946 | 4.1990 | 0.0 | 0.0 |
| 55–58°N | 2200-2700 BP | 8 | 8.8264 | 9.2451 | 0.0 | 0.0 |
| 55–58°N | 1700-2200 BP | 8 | 5.1265 | 5.6610 | 0.0 | 0.0 |
| 55–58°N | 1200-1700 BP | 8 | 5.2290 | 5.1811 | 0.0 | 0.0 |
| 55–58°N | 700-1200 BP | 8 | 7.4148 | 7.5432 | 0.0 | 0.0 |
| 55–58°N | 350-700 BP | 8 | 7.7318 | 8.0300 | 0.0 | 0.0 |
| 55–58°N | 100-350 BP | 8 | 9.9657 | 9.7019 | 0.0 | 0.0 |
| 55–58°N | 0-100 BP | 8 | 5.9466 | 6.4292 | 0.0 | 0.0 |
| 58–61°N | 2700-3200 BP | 5 | 1.1682 | 0.8087 | 6460.3 | 0.0 |
| 58–61°N | 2200-2700 BP | 5 | 0.0971 | 0.0635 | 6460.3 | 0.0 |
| 58–61°N | 1700-2200 BP | 5 | 0.9830 | 1.0185 | 6460.3 | 0.0 |
| 58–61°N | 1200-1700 BP | 5 | 4.1341 | 3.5431 | 6460.3 | 0.0 |
| 58–61°N | 700-1200 BP | 5 | 7.5405 | 6.1663 | 6460.3 | 0.0 |
| 58–61°N | 350-700 BP | 5 | 6.2959 | 5.9038 | 6460.3 | 0.0 |
| 58–61°N | 100-350 BP | 5 | 16.8673 | 15.8082 | 6460.3 | 0.0 |
| 58–61°N | 0-100 BP | 5 | 13.8977 | 12.8321 | 6460.3 | 0.0 |
| 61–64°N | 2700-3200 BP | 4 | 0.0000 | 0.0000 | 5899.7 | 0.0 |
| 61–64°N | 2200-2700 BP | 4 | 0.0000 | 0.0000 | 5899.7 | 0.0 |
| 61–64°N | 1700-2200 BP | 4 | 0.0000 | 0.0000 | 5899.7 | 0.0 |
| 61–64°N | 1200-1700 BP | 4 | 0.1089 | 0.0961 | 5899.7 | 0.0 |
| 61–64°N | 700-1200 BP | 4 | 0.6688 | 1.3251 | 5899.7 | 0.0 |
| 61–64°N | 350-700 BP | 4 | 1.3045 | 2.4516 | 5899.7 | 0.0 |
| 61–64°N | 100-350 BP | 4 | 1.3752 | 1.9049 | 5899.7 | 0.0 |
| 61–64°N | 0-100 BP | 4 | 0.7021 | 0.7106 | 5899.7 | 0.0 |
| 64–67°N | 2700-3200 BP | 0 | — | — | 15380.5 | 0.0 |
| 64–67°N | 2200-2700 BP | 0 | — | — | 15380.5 | 0.0 |
| 64–67°N | 1700-2200 BP | 0 | — | — | 15380.5 | 0.0 |
| 64–67°N | 1200-1700 BP | 0 | — | — | 15380.5 | 0.0 |
| 64–67°N | 700-1200 BP | 0 | — | — | 15380.5 | 0.0 |
| 64–67°N | 350-700 BP | 0 | — | — | 15380.5 | 0.0 |
| 64–67°N | 100-350 BP | 0 | — | — | 15380.5 | 0.0 |
| 64–67°N | 0-100 BP | 0 | — | — | 15380.5 | 0.0 |
| 67–70°N | 2700-3200 BP | 4 | 0.0000 | 0.0000 | 0.0 | 0.0 |
| 67–70°N | 2200-2700 BP | 4 | 0.0000 | 0.0000 | 0.0 | 0.0 |
| 67–70°N | 1700-2200 BP | 4 | 0.0000 | 0.0000 | 0.0 | 0.0 |
| 67–70°N | 1200-1700 BP | 4 | 0.0000 | 0.0000 | 0.0 | 0.0 |
| 67–70°N | 700-1200 BP | 4 | 0.0000 | 0.0000 | 0.0 | 0.0 |
| 67–70°N | 350-700 BP | 4 | 0.0000 | 0.0000 | 0.0 | 0.0 |
| 67–70°N | 100-350 BP | 4 | 0.0000 | 0.0000 | 0.0 | 0.0 |
| 67–70°N | 0-100 BP | 4 | 0.0000 | 0.0000 | 0.0 | 0.0 |

Reproduce the values and source-cell identities from a complete repository checkout, using the matching installed packages or that checkout’s source paths. The command reads the tracked LandClim source files, cohort table and `data/boundaries/normalized/nordic_country_boundaries.geojson` and `data/boundaries/raw/source_manifest.json`; a sparse checkout must include those inputs. Imported calculation sources must match the selected checkout by bytes and remain unchanged during the read:

```sh
python -m bijux_pollenomics_dev.landscape_history.landclim.cereal_share .
```

## Opposing changes within latitude bands

Each pair gives the area-weighted positive change and magnitude of negative change in percentage points of modeled total cover. Their difference is the signed band change. All seven consecutive transitions use the same eight-window cohort and full grid-cell areas at both dates. The empty 64–67°N band has no common cohort. Within each transition, summing the smaller magnitude across groups recovers cancellation between within-cell and band-mean turnover.

For a group on one matched cohort, let `P` be the weighted mean of positive
cell changes and `N` the weighted mean of their negative magnitudes. Splitting
each change by sign gives signed change `P − N` and mean absolute change
`P + N`. Because `P,N ≥ 0`, `|P − N| ≤ P + N` and
`(P + N − |P − N|)/2 = min(P,N)`. Summing the last identity across the five
declared groups gives the difference between within-cell and band-mean turnover.
The [exact represented-input witness](../../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/directional_witness.py)
checks the same cell identities, group values and binary64 area weights across
all seven transitions and nonempty bands; the
[source-bound tests](../../../packages/bijux-pollenomics-dev/tests/landscape_history/landclim/test_directional_witness.py)
compare those exact terms with the maintained consumer. The Lean checker
separately verifies the integer-scaled magnitude and cancellation identity;
Python scaling and the numerical consumer are not proved by that theorem.
The represented group changes retain nonzero closure residuals where present;
this identity does not silently normalize the source compositions or establish
that their changes sum exactly to zero.

The two resolutions can also be attributed jointly on one keyed cohort. For
cell `c`, group `g`, and taxon changes `Δ`, define `p_cg = Σ max(Δ,0)` and
`n_cg = Σ max(−Δ,0)` over the group's taxa. With positive area weights `w_c`
and `W = Σ w_c`, the area-weighted taxon L1 minus the L1 after grouping and
then pooling equals twice the sum of within-group cancellation
`Σ_cg w_c min(p_cg,n_cg)/W` and spatial cancellation
`Σ_g min(Σ_c w_c max(p_cg−n_cg,0), Σ_c w_c max(n_cg−p_cg,0))/W`.
The [finite integer-scaled theorem](../../../formal/Pollenomics/Statistics/WeightedCancellation.lean)
proves both stages for arbitrary finite lists and a positive common denominator.
The declared weights, taxon partition and cell identity are supplied inputs;
the theorem does not establish them.

For the 55–58°N 100–350 to 0–100 BP transition, the maintained owner selects
eight matched cells. On its represented taxon values and represented area weights,
within-group and spatial cancellation are approximately 5.924547 and 5.948268
percentage points, respectively. The signed closure residual is approximately
`1.96 × 10⁻¹³` percentage points. If `L` is the pooled grouped L1 and `R` the
signed closure residual, the paired positive/negative exchange is
`(L − |R|)/2`; interpreting `L/2` as exchange overstates it by `|R|/2`.
Here that correction is approximately `9.78 × 10⁻¹⁴` percentage points. The
[matched attribution](../../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/cancellation_source.py)
reuses the maintained cohort and verifies the retained source identities. Its
[tests](../../../packages/bijux-pollenomics-dev/tests/landscape_history/landclim/test_cancellation_attribution.py)
check the identified cell/group terms with the compiled directional checker;
they are not a machine-checked Python-to-Lean refinement. Their observed
agreement with rounded owner output is not a general binary64 error bound.

Attribution depends on operation order: two equally weighted cells with
opposite `(+1,−1)` and `(−1,+1)` changes in two taxa of one group have one
unit of within-group cancellation per cell if taxa are grouped first, but
zero within-group cancellation after pooling each taxon first. For unequal
closure, a positive change of two in one cell and negative change of two in a
cell with three times the weight has pooled L1 one and closure residual −1;
its half-L1 is 1/2 while its paired exchange is zero. Neither example implies
physical conversion or validates source rounding, area geometry or the
underlying ecological model.

Directional outputs are computed from represented group covers and areas with
exact rational accumulation before binary64 rounding. Subtracting the separately
rounded positive and negative magnitudes can lose a small signed residual; an
unrepresentable nonzero change is refused. This does not bound source-cover or
geometric-area error.

For each group and transition, the directional output also partitions the fixed
eligible cells by the sign of the represented group-cover difference and gives
their grid IDs and shares of eligible cell area. `fraction_exact` is the exact
rational share of the represented positive binary64 area weights; `fraction`
is its rounded binary64 value. Equality means equality of the represented group
covers, not a tolerance-based judgment of ecological change. A small nonzero
difference can reflect input or arithmetic rounding. For example, in 55–58°N
over 100–350 → 0–100 BP, cereals increase on 0.125839 of the eligible area,
decrease on 0.874161, and are unchanged on zero; their corresponding positive
and negative magnitudes are 0.069 and 3.187 percentage points. Area prevalence
and magnitude answer different questions. These shares describe the selected
eight-window Swedish-centre cohort, not all of Sweden or a probability of
physical conversion; an empty band has no area fractions.

The values derive from Fyfe et al. (2021), [PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075), CC BY 4.0; this license does not establish rights to the underlying pollen records. These are modeled cover changes, not observed conversions between specific groups.

| Band | Group | 100–350 → 0–100 BP | 350–700 → 100–350 BP | 700–1200 → 350–700 BP | 1200–1700 → 700–1200 BP | 1700–2200 → 1200–1700 BP | 2200–2700 → 1700–2200 BP | 2700–3200 → 2200–2700 BP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 55–58°N | conifers | +8.650 / −0.149 | +3.741 / −2.614 | +0.757 / −0.703 | +2.049 / −0.157 | +0.221 / −0.414 | +0.743 / −1.566 | +1.388 / −2.016 |
| 55–58°N | broadleaved trees | +5.019 / −0.919 | +0.000 / −10.761 | +1.097 / −3.485 | +1.029 / −4.293 | +3.975 / −0.372 | +1.872 / −3.930 | +2.977 / −4.555 |
| 55–58°N | shrubs heath | +2.293 / −9.307 | +5.035 / −3.382 | +2.511 / −3.219 | +1.388 / −7.209 | +1.846 / −3.833 | +3.555 / −1.609 | +4.123 / −5.000 |
| 55–58°N | non cereal herbs | +2.518 / −4.985 | +6.838 / −1.255 | +3.098 / −0.491 | +6.600 / −0.479 | +1.265 / −2.720 | +2.682 / −0.553 | +2.688 / −2.006 |
| 55–58°N | cereals | +0.069 / −3.187 | +2.770 / −0.372 | +0.885 / −0.449 | +1.125 / −0.053 | +0.353 / −0.321 | +0.230 / −1.425 | +2.467 / −0.067 |
| 58–61°N | conifers | +9.213 / −2.462 | +2.220 / −3.800 | +1.079 / −2.645 | +3.067 / −2.358 | +7.578 / −0.000 | +8.077 / −0.000 | +2.846 / −0.203 |
| 58–61°N | broadleaved trees | +0.412 / −2.726 | +0.901 / −4.479 | +3.319 / −6.263 | +0.000 / −4.364 | +0.668 / −6.604 | +0.921 / −7.950 | +0.916 / −3.599 |
| 58–61°N | shrubs heath | +1.025 / −2.828 | +0.000 / −3.560 | +1.551 / −0.000 | +2.503 / −0.197 | +0.407 / −1.598 | +0.158 / −2.040 | +0.653 / −0.884 |
| 58–61°N | non cereal herbs | +4.136 / −5.558 | +7.755 / −2.651 | +5.626 / −2.613 | +2.147 / −1.600 | +0.524 / −1.529 | +3.713 / −3.033 | +1.872 / −1.431 |
| 58–61°N | cereals | +0.052 / −1.265 | +3.615 / −0.000 | +0.567 / −0.620 | +0.802 / −0.000 | +0.555 / −0.000 | +0.155 / −0.000 | +0.000 / −0.171 |
| 61–64°N | conifers | +7.801 / −1.972 | +1.583 / −3.309 | +0.000 / −6.420 | +2.228 / −1.396 | +0.840 / −1.964 | +4.997 / −0.724 | +6.458 / −0.000 |
| 61–64°N | broadleaved trees | +0.086 / −2.849 | +1.142 / −2.928 | +0.000 / −2.500 | +0.000 / −6.544 | +3.236 / −1.285 | +2.927 / −5.339 | +0.000 / −6.880 |
| 61–64°N | shrubs heath | +0.000 / −7.229 | +1.931 / −1.533 | +4.931 / −0.369 | +0.666 / −1.576 | +1.987 / −0.093 | +0.263 / −0.846 | +1.149 / −1.180 |
| 61–64°N | non cereal herbs | +4.441 / −0.000 | +3.660 / −0.596 | +6.854 / −2.796 | +6.451 / −0.000 | +0.123 / −2.869 | +1.116 / −2.392 | +0.802 / −0.350 |
| 61–64°N | cereals | +0.056 / −0.332 | +0.053 / −0.002 | +0.340 / −0.039 | +0.172 / −0.000 | +0.025 / −0.000 | +0.000 / −0.000 | +0.000 / −0.000 |
| 64–67°N | conifers | — | — | — | — | — | — | — |
| 64–67°N | broadleaved trees | — | — | — | — | — | — | — |
| 64–67°N | shrubs heath | — | — | — | — | — | — | — |
| 64–67°N | non cereal herbs | — | — | — | — | — | — | — |
| 64–67°N | cereals | — | — | — | — | — | — | — |
| 67–70°N | conifers | +0.410 / −2.553 | +1.116 / −3.883 | +0.542 / −2.623 | +4.403 / −1.341 | +0.621 / −2.154 | +1.679 / −1.258 | +0.000 / −3.113 |
| 67–70°N | broadleaved trees | +2.625 / −2.712 | +1.743 / −1.581 | +0.000 / −3.547 | +4.846 / −0.000 | +2.211 / −2.014 | +1.947 / −3.306 | +2.466 / −1.850 |
| 67–70°N | shrubs heath | +0.174 / −0.935 | +0.000 / −1.515 | +1.278 / −0.040 | +0.378 / −0.193 | +0.296 / −0.603 | +0.634 / −0.000 | +0.405 / −0.041 |
| 67–70°N | non cereal herbs | +3.872 / −0.881 | +5.230 / −1.109 | +5.170 / −0.780 | +0.458 / −8.551 | +2.858 / −1.215 | +2.943 / −2.639 | +3.456 / −1.323 |
| 67–70°N | cereals | +0.000 / −0.000 | +0.000 / −0.000 | +0.000 / −0.000 | +0.000 / −0.000 | +0.000 / −0.000 | +0.000 / −0.000 | +0.000 / −0.000 |

Reproduce using the public-input reader; JSON includes source and executed calculation hashes:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=packages/bijux-pollenomics/src:packages/bijux-pollenomics-dev/src \
  python -m bijux_pollenomics_dev.landscape_history.landclim.directional_change --repository .
```

## Ambiguous Betula and tree-associated change

The tree-associated proxy assigns the operational conifer and broadleaved-tree groups to trees. To assess its Betula ambiguity, hold all other assignments fixed and allow any fraction of modeled Betula from zero to one. Corylus and Salix remain in shrubs/heath, as do the other members of that group; mixed life forms are not resolved here. No vegetation classification is inferred from pollen.

For each fixed recent-cohort grid, a shared fraction stays the same across both dates but may differ across grids. Its lower and upper bounds independently choose zero or one according to the sign of that cell's Betula change. The independently varying scenario allows each date's fraction to differ, giving the opposite-date endpoints. Bounds are area-weighted differences in percentage points of modeled total cover, not probabilities, evidence of dwarf birch, measured forest area, or bounds on other sources of uncertainty. For the 100–350 to 0–100 BP transition:

The calculation encloses the extrema for the represented binary64 cover and
area inputs using exact rational arithmetic and outward-rounded endpoints.
This does not bound error in the source covers or the preceding geometric
area calculation.

For cell `i`, let `wᵢ > 0` be its fixed full-cell area, `Tᵢ₀,Tᵢ₁` the
modeled tree-associated cover excluding Betula, and `Bᵢ₀,Bᵢ₁ ≥ 0` the
modeled Betula covers. For fractions in `[0,1]`, the modeled change is
`Σwᵢ[(Tᵢ₁ − Tᵢ₀) + fᵢ₁Bᵢ₁ − fᵢ₀Bᵢ₀] / Σwᵢ`. This expression is affine
in each fraction, so its extrema on either closed box occur at vertices. In
the shared scenario `fᵢ₀ = fᵢ₁`; in the independent scenario they may differ.
Every shared assignment is also an independent assignment, so the shared
interval is contained in the independent interval for the same represented
inputs and cohort. This argument concerns the conditional modeled scenario,
not whether either classification reflects the true vegetation.

For 61–64°N, every shared-fraction assignment yields a positive modeled
change within the stated bounds. The independent-fraction interval crosses
zero, so that scenario alone does not determine the sign. An
[exact represented-input witness](../../../packages/bijux-pollenomics-dev/tests/landscape_history/landclim/test_forest_scenario_vertices.py)
checks the 16 shared and 256 independent vertices of the four retained cells
against the consumer's outward-rounded bounds; it does not bound source or
area error or establish biological classification.

The table displays endpoints rounded to the nearest 0.001 percentage point;
these displayed values are summaries, not guaranteed outward enclosures. For
the shared 61–64°N scenario, an outward three-decimal enclosure is +2.848 to
+5.570 percentage points. The positive-sign conclusion uses the unrounded
represented-input bounds, not the nearest-rounded table endpoints.

| Latitude | Grid IDs | Shared fraction, pp | Independently varying fractions, pp |
| --- | --- | --- | --- |
| 61–64°N | 1082, 1128, 1178, 1180 | +2.849 to +5.569 | −10.258 to +18.676 |
| 64–67°N | none | unavailable | unavailable |
| 67–70°N | 1386, 1387, 1434, 1436 | −4.835 to +0.476 | −33.393 to +29.035 |

All seven recent transitions and all five bands can be regenerated using `python -m bijux_pollenomics_dev.landscape_history.landclim.forest_bounds --repository .`. The command reconciles Fyfe et al. (2021), [PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075), and pins inputs and calculation sources. The modeled archive is CC BY 4.0; this license does not establish rights to the underlying pollen records. The 64–67°N fixed cohort has no eligible common cells and is not replaced with a changing cohort.

## Changing support between adjacent windows

For each adjacent pair and five-band region, let A and B be the eligible
older and younger grid populations and I their intersection. For each additive
modeled cover, the signed change is `(mean(I, older) − mean(A, older)) +
(mean(I, younger) − mean(I, older)) + (mean(B, younger) − mean(I, younger))`.
Each population uses its own normalized full-cell spherical-area weights. The
calculation accumulates represented group covers and areas exactly before
rounding each mean or change, so equal displayed means need not imply a zero
change. This does not bound source-cover or geometric-area error. The
[complete table](support-decomposition.csv) includes population IDs, counts,
areas and normalized weights, the four means and the three terms in percentage
points. It covers all 24 adjacent source-window pairs and all five bands.
When I is empty, both available means are retained and all three terms are
unavailable; an empty date also leaves the difference unavailable. The
nonlinear cereal-to-non-tree ratio is excluded because it is not an additive
area-weighted cell mean.

The [source-bound exact witness](../../../packages/bijux-pollenomics-dev/tests/landscape_history/landclim/test_support_identity_witness.py)
reconstructs each older, younger and pairwise-intersection population for all
24 transitions and five bands. For every additive metric it forms the four
means as rational numbers from the represented binary64 cell covers and areas,
and checks the three-term identity before comparing each rounded result with
the maintained calculation. It checks grid identities and normalized weights,
including altered identity and weight controls, and preserves missing results
when an input population or intersection is empty. This verifies the identity
for the supplied represented areas; it does not enclose trigonometric or
spherical-geometry error and does not establish measured land areas.

For example, 58–61°N from 100–350 to 0–100 BP has six older, five matched and
five younger cells; its source OL terms are −1.4737, −2.2774 and 0.0000 pp,
summing to −3.7511 pp. In 64–67°N pairwise intersections can be nonempty
although no cell spans all eight recent windows; this result does not replace
the eight-window refusal. The support terms describe changes in the included
modeled cells and cannot identify vegetation conversion or causation. These
whole-cell, Swedish-center modeled estimates are not measured land areas.
The source is Fyfe et al. (2021), [PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075), CC BY 4.0; this license does not establish rights to the underlying pollen records.

The table is regenerated from the current checkout; the JSON hashes document
the current execution, not a retained historical producer receipt.

Regenerate the table with matching checkout sources and dependencies:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=packages/bijux-pollenomics/src:packages/bijux-pollenomics-dev/src \
  python -m bijux_pollenomics_dev.landscape_history.landclim.support_decomposition \
  --repository . --csv > artifacts/support-decomposition.csv
cmp artifacts/support-decomposition.csv reports/science/swedish-landscape-history/support-decomposition.csv
```

Omit `--csv` for JSON including source and calculation hashes. The reader
reconciles the published mean, standard-error and quality records before
calculation.

### Spherical area and sign enclosures

The geometry certificate checks all 650 exact source centres against the
published archive and the normalized one-degree rectangles. Each whole-cell
spherical area equals the cosine of centre latitude multiplied by the common
area factor for a sphere of radius 6,371.0088 km. That factor cancels in each
normalized mean. Rational bounds on π, sine and cosine enclose both the
normalized weights and the absolute spherical-model area. Covers retain the
calculation's existing represented values. These are arithmetic bounds for
the declared spherical surface and do not quantify land fraction, shoreline
uncertainty or field accuracy.

The certificate encloses the four means and all available support terms.
Where both dates use the same latitude weights, common coefficients cancel
before division. A strict sign reversal requires opposite signs throughout
the two relevant intervals. There are 41 strict reversals across the 1,150
comparable metric rows and 50 rows with an empty intersection. The compiled
checker verifies the signed interval verdicts. The source reader establishes
the cell ownership and geometric premises, including the distinct 64–67°N
pairwise and fixed supports.

The translated 58–61°N band has two memberships on the declared closed
±0.5° shift domain. The six-cell membership occurs at −0.5° alone. The other
five cells form the membership for every larger shift through +0.5°. The
certificate records each endpoint and open interval separately.

Use the compiled support-sign checker from the matching formal source and
record its executable SHA-256. The ordinary support-decomposition command
issues the certificate and can reopen it against the exact source archive:

```sh
python -m bijux_pollenomics_dev.landscape_history.landclim.support_decomposition \
  --repository . --geometry-certificate --checker "$SUPPORT_CHECKER" \
  --checker-sha256 "$SUPPORT_CHECKER_SHA256" > artifacts/support-geometry.json
python -m bijux_pollenomics_dev.landscape_history.landclim.support_decomposition \
  --repository . --verify-geometry artifacts/support-geometry.json \
  --checker "$SUPPORT_CHECKER" --checker-sha256 "$SUPPORT_CHECKER_SHA256"
```

## What high-quality support permits

The public LandClim II release's quality class selects a subset of the eligible
cells, not a probability sample. For 0–100 BP, the table asks what the
all-eligible area-weighted mean could be if only high-quality values were known.
Each remaining eligible cell is allowed any modeled cover from 0 to 100%; AL
is nested within OL. The bounds are marginal and do not assert that every pair
of marginal endpoints is jointly attainable. Values in the all-quality column
are descriptive calculations from the release, not validation of the subset.
Full-cell areas use the existing spherical weights. Excluded no-data or invalid
cells are outside the eligible denominator and their areas are shown separately.

The numerical output uses exact rational arithmetic on represented areas and
covers, with bounds rounded outward to binary64. The table rounds its values to
three decimal places for display and is not itself an outward enclosure. Neither
calculation bounds source-cover or geometric-area uncertainty.

| Latitude | High / eligible grids | Excluded area km² | OL: high; all; bounds (%) | AL: high; all; bounds (%) |
| --- | --- | --- | --- | --- |
| 55–58°N | 8 / 8 | 0 | 49.518; 49.518; 49.518–49.518 | 2.945; 2.945; 2.945–2.945 |
| 58–61°N | 2 / 5 | 6460 | 26.091; 27.888; 10.282–70.873 | 3.465; 3.876; 1.366–61.956 |
| 61–64°N | 0 / 5 | 0 | unavailable; 44.566; 0.000–100.000 | unavailable; 0.216; 0.000–100.000 |
| 64–67°N | 0 / 2 | 5127 | unavailable; 25.263; 0.000–100.000 | unavailable; 0.506; 0.000–100.000 |
| 67–70°N | 1 / 4 | 0 | 31.576; 42.840; 7.723–83.263 | 0.000; 0.000; 0.000–75.540 |

The JSON consumer also retains the **joint** AL/OL feasible triangle, with
vertices encoded as exact rational strings in percentage-cover units. For
fixed known high-quality contributions `(a, o)` and low-quality eligible-area
span `u`, its vertices are `(a,o)`, `(a,o+u)` and `(a+u,o+u)`. Every point
inside corresponds to an admissible common low-quality nested cover; a point
inside both marginal intervals can still fall outside this triangle. Revealing
a low-quality cell's values shrinks this support while preserving the same
eligible-area denominator. Duplicate grid identities or physical centers within a source window
are refused; no-data and invalid cells stay outside that denominator. These
bounds neither supply missing full-target area nor compare incompatible windows.

These are modeled-cover identification bounds for the eligible source cells;
they do not estimate quality error, unobserved geography, or observed vegetation.
The calculation retains grid IDs, normalized weights and areas for all 25 release
windows and checks the published source correspondence before reporting them.
Regenerate the JSON with matching checkout sources and dependencies using
`python -m bijux_pollenomics_dev.landscape_history.landclim.quality_bounds --repository .`.
The source is Fyfe et al. (2021), [PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075),
CC BY 4.0; this license does not establish rights to underlying pollen records.

An exact Lean arithmetic check binds the hypothetical standard-error envelope
to the retained Swedish diagnostic. For nonnegative represented ET/ST/OL
standard errors and an assumed common ±epsilon, the three deficits are at most
three epsilon exactly when nonnegative triangle-compatible lengths exist on a
one-third-scaled rational grid. The check addresses the conditional triangle
constraint only: it does not derive it from a source covariance, recover a
joint law, infer provider rounding or validate the modeled landscape.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** Source-bound Swedish-centre published REVEALS means are summarized in four, five and six latitude bands with fixed recent and changing-support views.

**Unsupported claim.** New raw-pollen or local LOVE reconstruction, national land-area census, measured vegetation accuracy, causal agricultural interpretation or quantitative Estonia reproduction.

**Actual verification performed.** The original 2,250 summaries and 650 native-row verification are retained. This presentation revision checks saved means and extrema, missing-window geometry, complete range scales, 30 focused tests and rendered exports; it does not rerun the pollen model.

**Remaining input or review.** Grid-centre support, coarse/mixed-life-form taxonomy and source age windows restrict interpretation; joint covariance and independent matched vegetation observations are unavailable. Resolver: Qualified Swedish palaeoecology, taxonomy, chronology and reference-data reviewers. Reopen when: A reviewed same-estimand physical source and matched independent observation packet supports a stronger claim.

**Cause category.** assumption|comparability|data|qualified review

**Consequence.** Retain the 64–67°N common-cohort gap, all source refusals, changing-support qualifications and unpooled source SEs.

**Precise next acceptance route.** Review the operational groups and geographical support, admit compatible independent reference observations, then freeze a separate accuracy protocol before evaluation.

**Negative or refused result.** 82 no-data cell/windows and one zero-mass composition excluded; eight recent five-band common-cohort summaries remain missing.

**Matched denominator.** 26 grids × 25 windows = 650 cell/windows; 567 valid; 2,250 layout/policy/weighting rows; five-band recent fixed support has 21 grids with 32 defined and 8 missing band/windows.

Retained evidence: [reports/science/swedish-landscape-history/result.json](result.json), [reports/science/swedish-landscape-history/trajectories.csv](trajectories.csv), [reports/science/swedish-landscape-history/independent-check.json](independent-check.json).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->
