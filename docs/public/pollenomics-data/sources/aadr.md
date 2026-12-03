---
title: AADR
audience: reader
type: explanation
status: canonical
owner: bijux-pollenomics-docs
last_reviewed: 2026-11-16
---

# AADR

AADR supplies release-owned human ancient-DNA metadata. The checked-in capture
preserves a named release, persistent dataset identity, two annotation tables,
and file identities so human samples can enter geographic publications without
becoming an unversioned background layer.

In this repository, “human ancient DNA” means the governed metadata view used
for identity, geography, chronology where supported, and contextual
publication. It does not mean genotype analysis, imputation, ancestry
inference, or a claim that the annotation panel is a complete census.

The current runtime consumes annotation metadata. It does not process AADR
`.geno`, `.ind`, or `.snp` genotype files and does not claim population-genetic
analysis.

Coordinate review checks the source decimal against latitude and longitude
limits before float conversion. A nonzero coordinate that would convert to zero
is recorded as `precision_loss`, while true zero remains a valid source value.
Reconciliation compares exact source-decimal pairs, so distinct source values
are not called equal merely because their floats round to the same number.
These are syntax and representation checks, not confirmation of a location.

## Annotation Release Acquisition

`collection.sources.aadr.download_aadr_anno_files` resolves native source file
identities and verifies TLS, declared sizes and available MD5 checksums before
publishing a complete release. Annotation files retain the 256 MiB per-member
ceiling; unknown sizes use the existing binary transport limit. The JSON release
manifest has a separate 16 MiB control profile.

Fresh destinations can opt into `access_evidence=True, size_evidence=True`.
This profile records whether the selected metadata entry omitted its size,
contained null, or declared an integer, separately from the bytes observed in
staging. It requires and checks the entry's MD5; a declared size, including
zero, must match the observed length. An absent or null size is unknown, not
an assertion that the provider declared the observed length. The canonical
selected-entry snapshot and its digest provide internal consistency, not an
authenticated provider response or a rights determination. Existing legacy
and access-only releases are not automatically migrated or overwritten by
this profile, and existing legacy validation remains unchanged.

Release resolution refuses an annotation member explicitly marked restricted
and refuses malformed restriction flags. A missing flag remains unknown; it
does not establish access rights. Legacy release manifests do not record
the distinction between a missing flag and an explicit `false` flag.

For a fresh destination, callers may opt into `access_evidence=True`. Its
versioned manifest stores each selected parsed file-entry snapshot, a canonical
JSON digest, and either `explicit_false` or `unknown`. Readers check the
snapshot against the selected file identity and status. This is an internal
consistency record, not the original response bytes, provider authentication,
current access permission, or a licence. Legacy unversioned manifests remain
unknown. Publication refuses to replace a legacy release with the versioned
format or downgrade a versioned release; use a fresh destination so existing
manifest-bound receipts are not silently invalidated.

All selected annotation members and the manifest are staged and validated before
the release directory is attached. Existing destinations require the exact
ordinary release namespace and an AADR manifest declaring the same version and
members. Aliases, special files, hardlinks and unowned entries are refused before
annotation acquisition. Other releases beneath the collection remain untouched.

Candidates, predecessors and refusal receipts remain outside the entire declared
collection root, in destination-owned artifact storage or a private same-volume
sibling. Failed acquisition preserves the prior release. If attachment or final
validation fails, recovery preserves all recoverable owned state and competing
foreign destinations; native error notes identify retained state. This contract
does not assert crash durability or inode compare-and-swap scheduling.

The low-level injected JSON writer retains its two-argument callback shape and
payload. It receives a verified kernel descriptor capability and must write to
that supplied path directly. Its basename and suffix are not release filenames;
callbacks that resolve, rename or derive other paths are outside that callback
contract. The ordinary SDK writer requires no customization.

## Checked-In Release

| Property | Governed value |
| --- | --- |
| requested release | `v66` |
| persistent dataset identity | `doi:10.7910/DVN/FFIDCW` |
| upstream Dataverse release | `10.0` |
| release timestamp | `2026-04-13T04:33:11Z` |
| annotation members | `1240K` and Human Origins (`HO`) |
| `1240K` annotation rows | 23,250 records after the header |
| `HO` annotation rows | 27,755 records after the header |

The two row counts are table populations, not a unique-individual total. A
person or genetic representation can occur across datasets, and identity must
be resolved through the source identifiers rather than by adding counts.

```mermaid
flowchart LR
    Dataset["persistent AADR dataset"] --> Release["release v66"]
    Release --> K1240["1240K annotation table"]
    Release --> HO["HO annotation table"]
    K1240 --> Normalize["release-aware sample metadata"]
    HO --> Normalize
    Normalize --> Scope["world, regional, and country selection"]
```

### Release Capture And Species Projection

The checked-in authority currently has two layers with different persistence:

| Layer | Current repository state | Consequence |
| --- | --- | --- |
| AADR release capture | `data/aadr/v66/` contains the release manifest and both annotation members | release identity, file membership, checksums, and source rows are directly inspectable |
| species-owned raw route | `data/adna/species/homo_sapiens/raw/aadr` links to the AADR capture | human species ownership is visible without copying the release |
| compact source-accountability review | `data/adna/species/homo_sapiens/review/aadr_v66_source_accountability.json` reconciles both panels | inspect source-row, Genetic-ID, panel, and source-reported political-entity denominators without treating them as scientific or product admission |
| species-owned normalized root | the governed directory exists but contains no checked-in member artifact | do not claim a persisted human normalized database from this root |
| country publication bundles | checked-in country CSV, GeoJSON, Markdown, summary, and manifest outputs | publication rows are derived directly through the release-aware annotation runtime and must be audited against both bundle membership and the AADR source row |

```mermaid
flowchart LR
    Capture["AADR v66 manifest and annotation rows"] --> Runtime["release-aware metadata projection"]
    Runtime --> Bundle["country bundle and manifest"]
    Capture --> RawRoute["Homo sapiens raw source route"]
    Capture --> Accountability["compact source-accountability receipt"]
    RawRoute -. no persisted members .-> Species["species normalized root"]
    Accountability -. no admission .-> Bundle
    Bundle --> Audit["publication member to release row"]
```

This boundary is narrower than a fully materialized human evidence database.
The country products are reproducible from the governed release and runtime,
but a consumer must not cite the empty normalized root or the non-admitting
accountability receipt as proof that a normalized or scientifically accepted
population was checked in.

### Publication Readiness Is Route-Specific

The current AADR lifecycle supports a release-to-country-publication route. It
does not support a claim that every intermediate evidence stage has been
persisted. Those are separate statements:

| Question | Current answer | Authority |
| --- | --- | --- |
| Can a source annotation row be inspected? | yes | named release member and checksum in `release_manifest.json` |
| Can a country feature be traced to its source row? | yes | country bundle membership plus the release-aware projection route |
| Is there a checked-in species-normalized human member database? | no | the species normalized root contains no governed members |
| Are the captured panels and source labels reconciled? | yes | compact source-accountability receipt with 51,005 source rows and 27,755 Genetic IDs |
| Is there a scientifically accepted species review population? | no | every admission boolean in the accountability receipt is false and qualified review remains outstanding |
| Does a published feature prove genotype processing? | no | the runtime consumes annotation metadata only |

The route can therefore reproduce a publication without pretending that a
different, empty route has been completed. A future species-normalization
workflow must create its own members, review decisions, and population receipt;
it cannot retroactively treat country exports as those missing authorities.

We [reconciled source IDs with the four country products](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/aadr-nordic-entities/README.md)
at the Genetic-ID level. The source panels report 1,325 IDs whose Political
Entity is exactly Denmark, Finland, Norway or Sweden; 1,231 appear in the
retained country products. All 94 omitted IDs lack source coordinates: one
each in Denmark and Norway and 92 in Finland. This explains product
membership without turning the source receipt's refused country-assignment,
map or scientific admission into approval.

## Read An AADR Member

An annotation row can carry genetic, individual, skeletal, publication,
repository, dating, locality, coordinate, data-type, and assessment fields.
These fields do not all have the same authority or precision.

| Claim | Evidence to retain | Boundary |
| --- | --- | --- |
| sample identity | genetic and persistent identifiers plus release member | labels can represent genetic data instances rather than unique persons |
| publication lineage | DOI, publication abbreviation, and repository locator | first publication and the publication of this representation may differ |
| chronology | method, mean and deviation, full source wording, and date class | direct and contextual dates must remain distinguishable |
| locality | source locality, political entity, latitude, and longitude | map precision cannot exceed source metadata precision |
| data posture | pulldown strategy, data type, libraries, and assessment | metadata does not substitute for genotype processing |

For a public claim, retain the AADR release and annotation member as well as the
row identity. A sample label without release context cannot explain later
coverage or metadata changes.

## Audit A Human aDNA Feature

1. Record the publication scope, product version, layer, and feature identifier.
2. Resolve the feature to its AADR annotation member and source row.
3. Confirm the release identity in `release_manifest.json`; do not infer it
   from the map filename or sample label.
4. Read locality and chronology from the annotation fields at their reported
   precision, including method and source wording where present.
5. Distinguish the genetic-data instance from a unique person before counting
   or joining `1240K` and `HO` rows.
6. Retain the product admission and geographic-scope decision separately from
   the source metadata.

This route separates three identities that are easy to conflate: the public
map feature, the release-versioned annotation row, and the represented person
or genetic data instance. A match at one level does not prove a match at the
others.

### Keep The Three Populations Separate

An AADR result may report three different populations. Each answers a
different question and must retain its own denominator:

| Population | Unit counted | Suitable claim |
| --- | --- | --- |
| annotation member | release-versioned table row | rows present in one named AADR member |
| projected metadata row | runtime-admitted representation | records that passed the declared metadata and geography rules |
| country bundle feature | member in a governed publication bundle | features published for one declared country scope |

Adding `1240K` and `HO` row totals is not a person count. Likewise, counting
country features is not a release total, because projection, geographic
membership, and cross-member identity can change the population. Any aggregate
must name the release, annotation member or members, admission rule, identity
unit, and publication scope.

## Release Changes Affect More Than Counts

| Release difference | Re-evaluate |
| --- | --- |
| member file added, removed, or renamed | dataset membership and publication input identity |
| row identity or aliases changed | cross-member deduplication and stable feature lineage |
| locality or coordinate changed | geographic scope, point geometry, and distance relations |
| chronology fields changed | temporal posture and cross-family comparisons |
| publication or repository locator changed | citation lineage and recoverability |
| assessment or data-type field changed | metadata interpretation without implying genotype analysis |

A release refresh is complete only when these semantic differences are
reviewed. Equal row counts do not establish equal evidence.

## Relationship To Animal aDNA

AADR is a release-oriented human metadata family. Animal aDNA is a
project-and-literature recovery system whose publication depends on curated
sample, locality, chronology, coordinate, and supporting-material evidence.
They may share a map and both represent direct sample evidence, but neither
inherits the other's recovery model, denominator, or fitness decision.

Spatial proximity between a human and animal point supports a qualified
geographic comparison. It does not establish contemporaneity, association, or
a shared archaeological context unless those dimensions are evaluated
separately.

### Review A Full Refresh As Population Reconciliation

A complete AADR release refresh must reconcile release members, annotation
rows, projected *Homo sapiens* records, and product members as distinct
populations. It must account for stable and changed identities, aliases across
`1240K` and `HO`, locality and chronology differences, projection refusals,
country membership, affected publications, additions, and removals.

The current compact receipt is narrower. It reconciles the captured panels and
records current-release source-row, Genetic-ID, coordinate, chronology, and
source-reported political-entity denominators. It does not record cross-release
deltas, projected product membership, projection refusals, or affected
publications. Equal release row counts do not establish equal people, equal
projections, or equal country products.

## Persisted Source Evidence Members

`collection.sources.aadr.materialization.members.materialize_aadr_evidence_members`
builds a new private seven-file bundle from one exact release. It reuses the
existing panel loader and reconciliation authority. The bundle separates source
files, physical source rows, release-scoped Genetic-ID members, coordinate claims,
chronology claims and explicitly unkeyed rows beneath a pinned manifest.

Each raw row has exactly one owner. Coordinate and chronology alternatives each
partition that owner's rows without selecting a preferred claim. Original token
text, decimal representations, short rows and extra columns remain inspectable.
Member identities bind the release manifest; they do not assert cross-release
person identity. Missing Genetic IDs retain an explicit unkeyed disposition.

`inspect_aadr_member_bundle` requires the manifest digest and original raw data
root. It checks complete file and ownership inventories, then reproduces the
table bytes from those raw panels. Rehashing an edited normalized claim cannot
establish source equivalence. Its member lookup returns the linked raw rows and
all coordinate and chronology claims after current file verification.

This materialization leaves the existing compact receipt unchanged. Its manifest
explicitly denies scientific admission, canonical chronology admission, country
membership and genotype processing. It does not publish map features or resolve
the independent review requirements above.

## Governing Surfaces

- `data/aadr/v66/release_manifest.json` governs persistent identity, upstream
  release, member files, sizes, and checksums;
- `data/aadr/v66/1240k/v66.1240K.aadr.PUB.anno` preserves the tracked `1240K`
  annotation population; and
- `data/aadr/v66/ho/v66.HO.aadr.PUB.anno` preserves the tracked Human Origins
  annotation population;
- `data/adna/species/homo_sapiens/raw/aadr` exposes the release through the
  species-owned source boundary; and
- `data/adna/species/homo_sapiens/review/aadr_v66_source_accountability.json`
  governs compact panel and source-label reconciliation without granting
  scientific, country, map, or product admission; and
- `docs/report/countries/<country>/` contains the derived AADR publication
  bundles whose manifests govern country membership.

Continue to [AADR exports](../publications/aadr-exports.md) for publication use,
[shared normalization](shared-normalization.md) for field lineage, and
[source comparison](source-comparison.md) before combining AADR with another
family.
