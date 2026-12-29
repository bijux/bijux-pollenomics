---
title: SMHI SVAR
audience: reader
type: explanation
status: canonical
owner: bijux-pollenomics-docs
last_reviewed: 2026-10-27
---

# SMHI SVAR

SMHI SVAR supplies official Swedish lake identity and geometry for
sampling-oriented products. It answers **which registered water body is the
candidate?** It does not answer whether that lake contains suitable sediment,
can be accessed, can be permitted, or is scientifically preferable.

SVAR is a sampling-domain family rather than direct biological or historical
evidence. Nearby pollen, ancient DNA, and archaeology remain owned by their
source families even when they contribute to a lake ranking.

## Current Capture

| Property | Governed value |
| --- | --- |
| source | SMHI SVAR |
| source surface | `https://vattenwebb.smhi.se/svarwebb/` |
| acquisition interface | WFS `lakes` type |
| manifest `generated_on` | `2026-06-22`; not an authenticated download timestamp |
| authority status | refused |
| admitted lake denominator | unavailable |
| source-reported count | retained in the capture receipt, not admitted as a governed denominator |
| publication layer key | withheld until authority admission |
| temporal posture | no time dimension |

SVAR authority is refused because the governing normalized registry is absent.
This unavailable governed denominator is not a claim of zero lakes or zero
scientific relevance. It prevents source-reported summary counts from being
promoted into current analytical or publication coverage.

Lantmäteriet publishes a separate [Hydrografi Nedladdning research-access
license](https://www.lantmateriet.se/globalassets/geodata/geodataprodukter/licensvillkor-hydrografi-nedladdning.pdf).
Eligible environmental research requires an approved application and accepted
terms; reuse and redistribution are conditional. This provides a route to
request a current official geometry layer. It does not grant this project
access, establish rights for the older SMHI `ms:lakes` export, or reconcile
their lake identities. The [source review](../../../report/source-relations/svar/normalized-export/README.md)
records the exact outstanding comparison.

SMHI's hydrology response, supplied on 27 October 2026, identifies the older
source as SVAR2016 and points to [SVAR2022 documentation](https://www.smhi.se/publikationer-fran-smhi/sok-publikationer/2024-05-21-svar-2022).
Its recommended geometry route covers designated waterbodies, so it cannot
silently replace the retained lake population. The response is partially
resolving: original acquisition dates, the exact `SVAR2016_3` revision,
layer-specific rights and complete population correspondence remain open.
The [provider and provenance account](../../../report/source-relations/svar/normalized-export/README.md#provider-response-and-documented-identities)
records the documented database meanings and the separate June, August and
September metadata dates. Those dates do not establish two timed downloads
or explain the net 42-count difference. No new registry or geometry was
acquired through this response.

## Shipped And Declared Surfaces

The source-family contract declares a normalized registry at
`data/svar/normalized/sweden_lake_registry.geojson`. The current repository
snapshot does not ship that complete registry file. It ships:

- `data/svar/raw/svar_lake_registry_manifest.json`, which records source,
  interface, acquisition date, and matched and normalized counts; and
- `data/svar/normalized/svar_summary.json`, which retains a source-reported
  count and `svar-lakes` layer identity without establishing current authority;
  and
- `data/svar/review/sweden_lake_candidate_registry.geojson`, a compact
  evidence-linked review registry with 99 unique official lakes, mapped areas,
  stable identities, and sampling-readiness gaps.

The compact review registry contains 96 evidence-linked official lakes plus
the official matches for four named southern Sweden targets; overlap between
those sets produces 99 unique members. It is deliberately a review surface,
not a misleading partial replacement for the complete normalized registry.

Published Sweden ranking tables retain member-level SVAR identifiers,
representative coordinates, source URLs, name diagnostics, water identities,
and mapped areas for the candidates they publish. Those product members are
auditable, but they are not a substitute for a portable checked-in copy of the
complete normalized registry.

```mermaid
flowchart LR
    WFS["SMHI SVAR WFS"] --> Capture["capture manifest<br/>source-reported count"]
    WFS --> Registry["declared normalized registry"]
    Capture --> Summary["checked-in count summary"]
    Registry --> Authority["authority admission"]
    Authority --> Review["99-lake evidence-linked review registry"]
    Review --> Candidate["stable lake candidate identity"]
    Candidate --> Ranking["Sweden ranking and sensitivity products"]
    Ranking --> FieldReview["identity, basin, access, permit, and field review"]
```

The trust boundary is explicit: the manifest and summary preserve a historical
source-reported count, while the compact registry establishes only its 99
reviewed members. Neither establishes the absent complete normalized registry
or authorizes a source-wide SVAR publication denominator.

For new proximity screens with polygonal inputs, distance is measured to the
registered water surface in the SWEREF 99 TM grid (EPSG:3006). A location on or
within the water surface has zero grid distance. Exterior boundaries, holes and
multipart geometry determine the distance elsewhere. Ring offsets and winding
do not change selection. Invalid geometry that could affect a nearby match and
distances indistinguishable from the 2.5 km threshold at computation precision
remain unresolved. The candidate map uses a stable interior point on the
normalized water surface. Point candidates retain their source-point haversine
distance even when polygons are present. A match with competing eligible points
and polygons remains unresolved because the two screening distances use
different metrics. The grid cutoff is an operational discovery rule, and its
arithmetic tolerance does not describe projection error or positional accuracy.
The historical point registry and its rankings retain their original
provenance. This proximity rule supports discovery and leaves physical core
identity and historical basin geometry open.

## Capture And Offline Replay

The collection adapter preserves exact WFS response bytes, request parameters,
retrieval times and SHA-256 receipts. One hits response establishes the requested
population; every page must reconcile its count and unique lake identities.
Unsupported geometry, missing or conflicting CRS, incomplete pages and changed
capture files refuse publication. Failed acquisition staging remains available
for diagnosis.

`collection.sources.svar.collection.replay_svar_data` produces a new family from
a pinned capture without network access. The supported capture profile declares
EPSG:3006 northing/easting and writes unrounded WGS84 longitude/latitude. XML
decoding follows the source declaration. Each normalized feature also retains
all occurrences of the ten consumed scalar fields as decoded native text and
attributes. Absent elements, empty elements, nil attributes and numeric zero
remain distinguishable. Raw XML retains lexical byte authority.

Area and elevation are converted to binary floating-point values. A nonzero
source value that would round to zero refuses replay, while true zero,
representable subnormal values and missing values remain distinct. Other
finite values may be rounded by the conversion. This rule applies to current
replay; it does not establish which code produced a historical export.

The replay manifest takes its WFS endpoint and capture identity from the
verified capture. Its provider portal URL is a configured reference, not a
claim that the portal was accessed during replay. A zero-feature capture is
retained and replayable, but it does not satisfy the nonempty provenance
capability. That capability requires two valid, equal positive counts and
nonblank source and WFS URLs; it does not confer publication approval.

Legacy display labels and the absent-country default remain explicitly labelled
derivations; they do not become source-native assertions. Capturing and replaying
a registry does not supply rights verification, scientific review, historical
shoreline evidence or authority admission. The current governed capture and
missing-registry posture above remain separate from this producer capability.

## Lake Identity Contract

| Field | What it establishes | What it does not establish |
| --- | --- | --- |
| registry ID or UUID | stable source identity for the water body | unique human-readable name |
| water identity | source-owned water object | sampling suitability |
| official geometry | present registry extent | historical shoreline or depositional basin |
| representative point | reproducible anchor derived from the polygon | optimal access or coring coordinate |
| retained `area_km2` | inherited normalized area value used for screening | independently recomputed polygon area, authenticated export-field units or basin/depth/sediment support |
| source URL | route back to the registry object | permanence of every displayed attribute |

Duplicate lake names are expected and must remain visible. A clean name match
cannot replace the registry identifier, UUID, geometry, and coordinate when a
candidate is cited or reviewed.

Area and representative-point provenance are separate. The present collection
adapter copies the WFS `AREA` scalar through numeric conversion into
`area_km2`; the candidate producer inherits this property for screening while
deriving a representative point from geometry. Neither independently computes
the polygon's area. This describes the maintained implementation and does not
authenticate the historical producer of the privately retained normalized
export. Its missing original WFS pages and unqualified export-field units/CRS remain
part of the source review.

The [lake-chart source account](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/swedish-lake-chart-catalogue-context.md#comparison-with-retained-registry-attributes)
compares three retained review area attributes with the separately received
Finjasjön, Havgårdssjön and Östra Ringsjön panels under their exact `sjoid`
values. Their differing area statements do not establish common measurement
support or temporal change. Retained `sj_vatten_id` values correspond to the
collector's separate `SJVattenID` field; the displayed EU-style waterbody
identifiers are not authenticated aliases. No value, area-screen outcome,
registry authority or field status changes through this comparison.

### Lake, Candidate, And Sampling Location Are Different Objects

| Object | Governing identity | Supported claim |
| --- | --- | --- |
| registered lake | SVAR registry ID, UUID, water identity, and source geometry | which official water body the record represents |
| ranking candidate | product version, lake identity, representative point, mapped area, scenario, and evidence packet | how the lake compares under one declared decision-support model |
| fieldwork target | reviewed access, basin, bathymetry, sediment, permit, safety, and sampling rationale | where a field team may investigate |
| sampling station | field-owned coordinate, method, date, and observation record | where a specific visit or sample was actually made |

```mermaid
flowchart LR
    Lake["registered lake identity"] --> Candidate["ranked candidate"]
    Candidate --> Review["field feasibility review"]
    Review --> Target["fieldwork target"]
    Target --> Visit["sampling station or visit"]
```

The transitions are decisions, not aliases. The representative point used for
distance calculations must not be copied forward as a coring coordinate, and
a high-ranked lake does not become an approved field target without the
missing field-owned evidence.

## From Registry To Decision Support

```mermaid
flowchart LR
    Lake["SVAR lake identity and geometry"] --> Eligibility{"candidate eligibility"}
    Eligibility -->|excluded identity class| Outside["outside shortlist"]
    Eligibility -->|human aDNA within 50 km| Bands["10–50 km evidence bands"]
    Bands --> Aggregate["aggregate ordering"]
    Bands --> Consensus["scenario consistency"]
    Aggregate --> Preparation["fieldwork-preparation screen"]
    Consensus --> Preparation
    Preparation --> Decision{"expert field decision"}
```

The registry owns the candidate, not the surrounding evidence. Distance bands
join governed records around the candidate under a declared model. The model
may prioritize review; it cannot convert registry presence into a sampling
recommendation.

## Audit A Lake Candidate

1. Record the publication version, ranking surface, and scenario.
2. Resolve the row to its SVAR registry ID, UUID, water identity, and source
   URL; use coordinates to disambiguate repeated names.
3. Confirm the representative-point method and mapped area.
4. Read the nearby evidence as separately owned source-family inputs.
5. Inspect aggregate, consensus, sensitivity, and preparation outputs rather
   than quoting an ordinal rank alone.
6. Treat bathymetry, sediment preservation, access, permits, and field safety
   as independent evidence required before a sampling decision.

### Qualify Coordinates And Mapped Area

Fieldwork matching accepts finite WGS84 longitude and latitude within their
standard ranges. All positions in a source lake geometry are checked before a
representative point is used. It does not wrap source longitude automatically;
rejected coordinates remain in their original source bytes, identified by the
review's input digest. If an invalid lake coordinate prevents a reliable nearest
comparison, pollen matches are withheld. These checks do not authenticate the
source CRS or establish geometry topology.

A mapped-area value contributes to the sampling screen only when it is a finite,
nonnegative number with an explicit `km2` unit declaration. Missing, invalid or
unit-unverified area contributes no area-based suitability score. A source unit
declaration does not authenticate the provider's WFS field mapping or establish
bathymetry, sediment suitability or permission to sample. Numeric tokens are
checked at the normalized input boundary; an earlier provider-to-normalized
conversion is not authenticated by this check.

### Review A Refresh From Registry Identity Outward

Start with SVAR IDs, UUIDs, source URLs, names, and water geometries. Then
compare the representative-point method and only afterward recompute
eligibility, distance bands, rankings, and fieldwork-preparation surfaces. A
changed centroid can alter every proximity result without changing the lake
identity. A changed rank can leave the registry record untouched. The refresh
receipt names which boundary changed instead of attributing every difference
to “the lake.”

## Governing Surfaces

- `data/svar/raw/svar_lake_registry_manifest.json` governs capture identity and
  source-scale counts;
- `data/svar/normalized/svar_summary.json` governs the checked-in summary;
- `data/svar/review/sweden_lake_candidate_registry.geojson` governs the
  evidence-linked candidate population, mapped areas, and sampling gaps;
- `data/source_family_contracts.json` declares lifecycle ownership;
- `data/source_spatiotemporal_posture_registry.json` declares sampling-domain,
  distance, and no-time postures; and
- [Sweden lake priorities](../../nordic-atlas/sweden-lake-priorities/index.md)
  explains the derived ranking, sensitivity, and field-review boundaries.

Continue with [source comparison](source-comparison.md) before combining SVAR
with another family and [publication reports](../publications/reports.md) when
reusing a ranked candidate.
