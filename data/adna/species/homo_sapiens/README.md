# Homo Sapiens Ancient-DNA Evidence View

`Homo sapiens` is the species-owned route for the requested AADR metadata
release `v66`. The planned `raw/aadr` link refers to the source-family
root without copying or forking captured files. It may be dangling before
capture. Planned paths and observed readable files are different states.

```mermaid
flowchart LR
    Release["AADR release manifest"] --> Panels["1240K and Human Origins annotations"]
    Panels --> Raw["human species raw view"]
    Raw -. "requires separate admission" .-> Normalized["governed normalized human evidence"]
    Panels --> Accountability["compact source accountability"]
    Accountability -. "does not admit records" .-> Product["product membership"]
```

## Current Material State

| Surface | Present state | Supported conclusion |
| --- | --- | --- |
| `raw/aadr` | planned; not inspected | planned source-family link; not a release or rights decision |
| `raw/aadr/v66/release_manifest.json` | planned; not inspected | requested release identity; validation and admission are separate |
| `raw/aadr/v66/1240k/v66.1240K.aadr.PUB.anno` | planned; not inspected | requested 1240K annotation; validation and admission are separate |
| `raw/aadr/v66/ho/v66.HO.aadr.PUB.anno` | planned; not inspected | requested Human Origins annotation; validation and admission are separate |
| `review/aadr_v66_source_accountability.json` | planned; not inspected | requested accountability receipt; validation and admission are separate |
| `normalized/` | planned; not inspected | inspect the governed members before claiming lifecycle completeness |
| `manifests/` | planned; not inspected | inspect the governed members before claiming lifecycle completeness |
| `reports/` | planned; not inspected | inspect the governed members before claiming lifecycle completeness |

Availability is a read-only observation at generation time, or explicitly
uninspected when no root was supplied. An inspected render concerns only the
data root supplied to the generator; its observations do not transfer to
another checkout. Portable repository readers retain the uninspected plan.
Readability does not establish source validity or redistribution rights.
A matching manifest release label is not
checksum verification, an authenticated capture, validated annotation content
or scientific admission. Directory contents and any accountability receipt
require their own governed validators. No source files are created by this
layout command, and a complete raw-to-normalized-to-admitted lifecycle is not
established by this table.
A compact source-accountability receipt, when available, remains a separate
non-admitting review surface.

## Inspect The Capture

1. Open `raw/aadr/v66/release_manifest.json` and confirm the persistent dataset
   identity, requested release, member paths, hashes, and retrieval metadata.
2. Select the 1240K or Human Origins annotation member explicitly; do not
   treat the panels as interchangeable or add their row counts without a
   deduplication contract.
3. Preserve the source-native genetic identifier, panel identity, release,
   location fields, temporal fields, and publication lineage used by the
   query.
4. Follow any published descendant to its product manifest and geography
   decision rather than treating presence in an annotation file as automatic
   atlas or country membership.
5. Use the compact accountability receipt for panel and source-label
   denominators, while stating that normalized membership and product admission
   require their own current evidence.

## Evidence Boundary

This surface is metadata-only. It does not contain genotype calls, sequence
reads, imputation, kinship analysis, population-genetic inference, or a
repository-owned genotype processing workflow. Geographic labels and
coordinates in AADR metadata describe the retained source record at its
declared resolution; they do not create archaeological-site precision.

A retained country or world report may remain inspectable at its named
version even while this species lifecycle is incomplete. That publication is
a governed product artifact, not proof that missing normalized or review
authorities exist. Rebuildability, source capture, and retained publication
are separate claims and must be reported separately.

## Required Evidence For A Stronger Posture

A complete human species lifecycle would still require a versioned normalized
member set, locality and chronology semantics, product admission records, and
traceability from every published member back to its AADR release member. The
validated accountability receipt can close source-row and panel-reconciliation questions;
it does not close those downstream scientific boundaries.

<!-- bijux-layout:human-source-view:sha256=109d1168d81e5e7b32abb95818e55607a0ffc0b8297055ec1d9fe79729fd23c0 -->
