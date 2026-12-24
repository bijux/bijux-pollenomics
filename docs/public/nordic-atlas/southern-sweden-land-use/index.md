---
title: Southern Sweden Land-Use Synthesis
audience: reader
type: explainer
status: canonical
owner: bijux-pollenomics-docs
last_reviewed: 2026-08-01
---

# Southern Sweden Land-Use Synthesis

This surface asks a time-aware question: **what modeled vegetation and governed
archaeological or ancient-DNA context overlap each published LandClim window
around six named southern Sweden places?** It does not treat nearby records as
one event, and it does not turn a wetland into a lake candidate.

The complete machine-readable product contains 150 rows: 25 LandClim windows
for each of four registered lakes and two archaeological wetland contexts.
Every row keeps its own BP interval, source-owned values, spatial rule, and
overlapping-context counts.

## The Join In One Picture

```mermaid
flowchart LR
    Target["named place"] --> Identity{"registered lake?"}
    Identity -->|yes| SVAR["SVAR identity and area"]
    Identity -->|no| Wetland["archaeological wetland context"]
    SVAR --> Cell["containing LandClim grid cell"]
    Wetland --> Cell
    Cell --> Window["one published BP window"]
    Window --> Spatial["records within 20 km"]
    Spatial --> Temporal{"numeric intervals overlap?"}
    Temporal -->|yes| Joined["time-compatible context count"]
    Temporal -->|no| Separate["spatial context only"]
```

The order matters. Identity is settled before evidence is joined. Spatial
proximity is tested before temporal overlap. A record that fails the temporal
test remains visible in its source product, but it does not enter the
same-window count.

## Read The Vegetation Columns Correctly

LandClim dataset 937075 publishes REVEALS model estimates as percentage cover.
The synthesis retains the source codes rather than inventing new categories:

| Displayed field | Governed source value | Meaning |
| --- | --- | --- |
| source tree and tall-shrub proxy | `ET + ST` | published evergreen and summer-green land-cover aggregates, including tall shrubs |
| operational tree-assigned proxy | 14 assigned taxa | three conifer and eleven broadleaved-tree taxa; an analytical grouping |
| open land | `OL` | total open-land cover |
| grassland | `GL` | grassland and herb plant-functional type |
| agricultural land | `AL` | agricultural-land/cereal plant-functional type |
| Cerealia-type vegetation cover | `Cerealia.t` | pollen-based reconstructed cereal-type vegetation cover |
| rye vegetation cover | `Secale` | pollen-based reconstructed rye vegetation cover |

`Cerealia.t`, `Secale`, and `AL` are valuable land-use indicators, but none is
an observed field boundary or proof that cultivation occurred at the named
target. They describe the containing model cell for one published time window.

The operational tree-assigned group contains conifers `Abies.alba`, `Picea`,
and `Pinus`, and broadleaved taxa `Alnus.glutinosa`, `Betula`,
`Carpinus.betulus`, `Carpinus.orientalis`, `Castanea`, `Fagus.sylvatica`,
`Fraxinus`, `Quercus.deciduous`, `Quercus.evergreen`, `Tilia`, and `Ulmus`.
It excludes operational shrub and heath assignments such as `Corylus.avellana`,
`Juniperus`, and `Salix`. This is a declared convention, not an authenticated
source botanical classification. Neither proxy directly measures local forest.
The historical `forest_cover` field retains the source `ET + ST` value; it is
not a shrub-exclusive tree estimate. The retained historical JSON and CSV do
not include the operational tree-assigned sum; the values below are calculated
from the retained source taxa for the named cell and windows. The separate
[source-bound vegetation proxy export](vegetation-proxy-values.csv) and its
[machine-readable definitions and provenance](vegetation-proxy-values.metadata.json)
provide both definitions for all 150 retained target-window rows, with their grid
and source-record identities. Six targets share two grids; repeated target rows
are not independent grid observations. These derived values remain modeled
regional estimates rather than observed local forest measurements.

Source: Fyfe, Ralph M; Githumbi, Esther; Trondmann, Anna-Kari; Mazier, Florence;
Nielsen, Anne Birgitte; Poska, Anneli; Sugita, Shinya; Woodbridge, Jessie;
LandClimII contributors; Gaillard, Marie-José (2021): *A full Holocene record of
transient gridded vegetation cover in Europe* [dataset]. PANGAEA,
[doi:10.1594/PANGAEA.937075](https://doi.org/10.1594/PANGAEA.937075),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The export also uses
the retained Swedish synthesis to identify target-window owners.

The v2 JSON and CSV retain the legacy field names `cereal_type_pollen_cover`
and `rye_pollen_cover`. Both hold reconstructed vegetation cover percentages,
not measured pollen percentages. The retained historical reader report and its
machine data use the earlier pollen-cover wording; read those labels according
to this source definition. Their retained replay receipts document the original
product and do not establish an updated producer run.

## Availability in Newly Generated Synthesis Rows

Newly generated v2 JSON rows and CSV records include `landclim_value_posture`:

| Value | Meaning |
| --- | --- |
| `available` | The source taxon vector has positive mass; individual cover values can still be zero. |
| `unavailable_source_placeholders_replaced_with_null` | The source quality class reports no pollen data. |
| `invalid_zero_mass_replaced_with_null` | All 31 source taxon values are zero, so the model cover values are unavailable. |

Unavailable rows retain their source time window and quality class; modeled
cover fields are null in JSON and empty in CSV. The reader report's latest-slot
table shows the most recent source time slot, even when unavailable, and does
not substitute an older available estimate. Historic payloads without the new
field have an unrecorded availability posture; the retained v66 outputs and
their receipts have not been regenerated by this producer change.

## A Worked Reading: Finjasjön

For the 100–350 BP window around Finjasjön, the published model cell reports:

| Measure | Percentage cover |
| --- | ---: |
| source tree and tall-shrub proxy (`ET + ST`) | 29.224 |
| operational tree-assigned proxy | 26.357 |
| open land | 70.776 |
| agricultural land | 22.139 |
| Cerealia-type vegetation cover | 1.319 |
| rye vegetation cover | 20.820 |

Seven SEAD sites have at least one numeric source-record interval that both lies
within 20 km and overlaps this window. The correct reading is that modeled
open/agricultural cover and time-compatible archaeology context coexist in the
declared cell and window. It is not evidence that those seven sites caused the
vegetation estimate or cultivated the shore of Finjasjön.

Now compare 0–100 BP: `ET + ST` is 44.300, tree-assigned is 41.732, open land 55.700, agricultural land
5.950, Cerealia-type vegetation cover 2.131, and rye vegetation cover 3.819.
The change is a model comparison between two published windows. Explaining why
it changed requires additional historical and ecological evidence.

Definition can change the direction of a comparison. For grid 779 from
10,200–10,700 to 9,700–10,200 BP, the retained displayed `ET + ST` values
increase by 21.577192 percentage points while the tree-assigned sum decreases
by approximately 16.627538 points. Source-precision and displayed differences
are checked separately. Among 48 distinct adjacent transitions across grids 779
and 829, 17 have opposite signs; among 45 high/high-quality pairs, 15 do. The
57 opposite target transitions count repeated targets within the same grids and
must not be treated as 57 independent grid transitions. These comparisons do
not establish local forest change or causation.

The finite checker verifies the supplied target-to-grid joins, distinct window
roster, sign counts, high-quality subset and named source and displayed deltas.
It is conditional on the decoded retained source values and the stated taxon
assignment; it does not authenticate those inputs or establish ecological
causation.

## What Counts As Temporal Agreement

Two intervals overlap when they share at least one BP year. For a LandClim
window 700–1200 BP:

```text
SEAD 850–980 BP       -> overlaps and may enter the count
human aDNA 1100–1400  -> overlaps and may enter the count
animal aDNA 1500–1700 -> does not overlap
undated SEAD site     -> spatial context only
```

This deliberately simple rule prevents a broad place label or undated point
from becoming same-period evidence. It also means overlap is not equivalence:
a 100-year interval and a 1,000-year interval can overlap while carrying very
different precision.

## Governed Place Decisions

| Requested place | Product class | Decision |
| --- | --- | --- |
| Finjasjön | registered lake | include in lake review and temporal synthesis |
| Östra Ringsjön | registered lake | include in lake review and temporal synthesis |
| Havgårdssjön | registered lake | include in lake review and temporal synthesis |
| Bjäresjösjön | registered as `Bjäresjö` | include under official SVAR identity |
| Gullåkra | archaeological wetland context | exclude from lake ranking; retain here |
| Vesums mossar | archaeological wetland context | exclude from lake ranking; retain here |

The distinction prevents two opposite errors: silently losing the wetlands,
or pretending they are registered lake-sampling basins. Their coordinates are
project-area positions derived from the Höje å archaeological report and are
not proposed coring coordinates.

## How To Explore The Time Series

1. Choose one target and one BP window.
2. Read the source `ET + ST` tree-and-tall-shrub proxy and open land first; they partition the modeled land-cover
   surface and should total approximately 100 percent.
3. Read `AL`, `Cerealia.t`, and `Secale` as related but non-interchangeable
   modeled indicators.
4. Inspect SEAD, human aDNA, and animal aDNA counts only after checking the
   20 km rule and interval overlap.
5. Follow the source-owned records before proposing an explanation.
6. Compare adjacent windows, then ask whether the apparent change survives
   uncertainty, model resolution, and independent evidence.

## Claims This Surface Refuses

- proximity proves association;
- interval overlap proves contemporaneity at fine resolution;
- reconstructed cereal-type vegetation cover equals cultivated acreage;
- an archaeological wetland is a lake candidate;
- a high lake rank authorizes coring;
- absence from an overlap count means absence from the historical landscape.

## Governing Outputs

- [Reader report](../../../report/countries/sweden/sweden_land_use_synthesis_v66.md)
- [Complete JSON](../../../report/countries/sweden/sweden_land_use_synthesis_v66.json)
- [Complete CSV](../../../report/countries/sweden/sweden_land_use_synthesis_v66.csv)
- [Product replay and semantic diff](../../../report/countries/sweden/land-use-replay/README.md)
- [Sweden lake priorities](../sweden-lake-priorities/index.md)
- [LandClim source guidance](../../pollenomics-data/sources/landclim.md)
- [SEAD handbook](../../pollenomics-data/sources/sead-handbook.md)
- [Temporal semantics](../../pollenomics-data/evidence/temporal-semantics.md)
