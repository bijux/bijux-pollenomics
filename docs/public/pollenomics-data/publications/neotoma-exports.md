---
title: Neotoma Exports
audience: reader
type: explanation
status: canonical
owner: bijux-pollenomics-docs
last_reviewed: 2026-09-29
---

# Neotoma Exports

Neotoma exports provide Nordic pollen-site context from the Neotoma
Paleoecology Database. The normalized point layer combines stable site
identity, location, collection summaries, source links, and explicit temporal
semantics. A separate governed relational snapshot preserves sample, age,
variable, observation, chronology, and conflict detail without converting a
site-level age envelope into sample-event chronology.

## Current Governed Surface

New Neotoma temporal reviews refuse duplicate source or projected site IDs and
projected IDs absent from the source population. Version 6 retains unavailable
dataset, sample and compact chronology counts as unavailable instead of reporting
them as zero. Existing version 4 and 5 reviews remain readable. The retained
review below has not been regenerated.

The retained review covers **200 source sites**. Country attribution projects
193 into the Nordic point layer and excludes 7 pending review. Among the 193
projected sites, the temporal postures are:

| Posture | Sites | Permitted reading |
| --- | ---: | --- |
| `contextual_label_only` | 169 | display source age-range context, not numeric overlap |
| `unresolved` | 24 | no temporal comparison |

All 169 contextual sites have BP-labelled source age ranges; these summarize
extrema and do not establish continuous coverage. The compact point layer has
zero numeric site intervals. Sample-owned chronology and age claims in the
relational snapshot retain their own comparability decisions.

```mermaid
flowchart LR
    Source["200 source sites"] --> Projected["193 projected sites"]
    Source --> Excluded["7 excluded pending country review"]
    Projected --> Context["169 contextual labels"]
    Projected --> Unresolved["24 unresolved"]
```

## Artifacts And Identity

- `data/neotoma/normalized/nordic_pollen_sites.csv` is the tabular normalized
  surface;
- `data/neotoma/normalized/nordic_pollen_sites.geojson` is the mapped point
  surface; and
- `data/neotoma/review/temporal_review.{json,csv,md}` exposes the temporal
  classification and its point-layer denominators;
- `data/neotoma/relational/manifest.json` binds the multipart v2 relational
  surfaces and their hashes.

The relational snapshot accounts for 200 sites, 209 datasets, 206 collection
units, 12,388 samples, 23,281 age claims, 384 chronologies, 2,798 chronology
controls, 1,262 variables, and 370,936 observations. The current
[relationship validation](../../../report/source-relations/neotoma/README.md)
preserves 33 conflicts and 52 orphans as explicit review
surfaces. The 33 conflicts include 32 chronology-control payload conflicts and
one same-age-type default chronology conflict; distinct radiocarbon and
calibrated defaults are permitted. Country attribution assigns 193
sites and leaves 7 review-blocked under `UNASSIGNED`; no unresolved site is
silently assigned for propagation.

The `data/neotoma/normalized/` tree owns the repository representation used by
publication, while `data/neotoma/review/` owns its temporal fitness findings.
Copies under `docs/report/` are product members governed by their bundle
manifests; they do not replace the normalized site identity, temporal posture,
or review denominator.

`record_id` retains Neotoma site identity. Site name or coordinates are not
safe substitutes: names can recur, coordinates can be revised, and one site
can contain multiple collection units, datasets, samples, or taxa.

## Temporal Contract

In the current compact point layer, `time_start_bp`, `time_end_bp`, and
`time_mean_bp` are null. The temporal-semantics object records the source
context, posture, and comparison note. Site extrema do not establish continuous
coverage and are not numeric intervals for overlap filtering. Use sample-owned
chronology claims for numerical comparisons when their own posture permits it.
An overlap between eligible intervals does not by itself establish a shared
event or a causal relationship.

## Worked Record: Abborrtjärnen

Neotoma site `13338`, **Abborrtjärnen**, is published at `14.45, 63.88333` in
Sweden. Its retained source age-range label is `-52 to 9815` calibrated
radiocarbon years BP. The retained record reports one collection unit, one
dataset, 107 samples, and a recorded compact `taxon_count` of 94;
the exported map still has one site feature. Those counts describe nested source
content; they are not additional independent map observations.

The current producer counts distinct source taxon ID and reported-name combinations;
one ID paired with two different names contributes two combinations. A missing
name is an empty value in its combination. When the ID is absent, the producer
uses the reported name alone; if both are absent, the count is unavailable.
This source count is not a count of unique biological taxa.
The retained value of 94 cannot be reconstructed from the compact snapshot alone,
which omits the individual source datum rows.

| Field | Governed reading |
| --- | --- |
| `record_id: 13338` | stable Neotoma site identity |
| `-52 to 9815` calibrated radiocarbon years BP | source site extrema, displayed as context |
| `contextual_label_only` | the site range is not eligible for numeric overlap filtering |
| null numeric time fields | no compact site interval, midpoint, or duration is asserted |
| unresolved time window | no single temporal window is assigned |

The site extrema aggregate source records and do not establish continuous
coverage. Sample-owned chronology claims must support any numeric comparison.

```mermaid
flowchart LR
    Site["Neotoma site 13338"] --> Content["1 collection / 107 samples / taxon_count 94"]
    Site --> Span["-52 to 9815 BP source extrema"]
    Content --> Feature["one published site feature"]
    Span --> Context["contextual label only"]
    Context --> Caveat["not sample-event chronology"]
```

## Reuse Contract

Carry the site identifier, source URL, geometry, collection counts, original
age-unit labels, temporal posture, caveats, and review version together. Name
the denominator: 200 source sites, 193 projected sites, 169 contextual labels,
or 24 unresolved projected sites. None of the projected compact site records
provides a numeric interval for time filtering.

Continue to [Neotoma source guidance](../sources/neotoma.md) for acquisition
and source semantics, [maps](maps.md) for spatial comparison, and
[chronology guidance](../evidence/chronology.md) for cross-family time claims.
