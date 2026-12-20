# Atlas Evidence Surface

Mapped Homo sapiens localities are direct atlas evidence. Non-human ancient-DNA support becomes direct atlas evidence only where tracked species-owned locality rows exist. Approximate coordinates, regional leads, comparator species, and mixed-species claims still require explicit caution.

## Species Evidence

| Species | Contribution | Interaction | Dataset bucket | Curated projects | Geography posture | Chronology posture | Rationale |
| --- | --- | --- | --- | ---: | --- | --- | --- |
| Homo sapiens | direct | increases_confidence | paper_pinned_core | 0 | mapped_locality_points | mapped_sample_chronology_available | Homo sapiens atlas evidence is direct because the runtime owns mapped sample and locality metadata.; The current human layer remains metadata-only and does not imply genotype-aware interpretation. |
| Anas platyrhynchos domesticus | too_weak | refused | reject_or_out_of_scope | 0 | no_curated_nonhuman_geography | no_curated_nonhuman_chronology | This species remains too weak for atlas contribution because curation or archive proof is still incomplete. |
| Bos indicus | too_weak | refused | reject_or_out_of_scope | 0 | no_curated_nonhuman_geography | no_curated_nonhuman_chronology | This species remains too weak for atlas contribution because curation or archive proof is still incomplete. |
| Bos taurus | direct | decreases_confidence | archive_verified_needs_paper_pinning | 1 | mapped_locality_points_with_mixed_precision | mapped_locality_bp_windows_available | This species now has tracked mapped locality rows and can act as direct atlas evidence with explicit locality caveats.; Some mapped animal leads remain non-Nordic or comparator context and should not be flattened into Nordic domestication claims.; Current blocking reasons reduce confidence rather than strengthening the atlas narrative.; Cattle remains under a mixed-species rule, so wild or progenitor context cannot be flattened into domesticated-core support. |
| Camelus dromedarius | direct | increases_confidence | paper_pinned_core | 2 | project_level_sites_known_but_not_runtime_mapped | project_level_chronology_without_locality_alignment | This species now has tracked mapped locality rows and can act as direct atlas evidence with explicit locality caveats. |
| Canis lupus familiaris | direct | increases_confidence | paper_pinned_core | 3 | project_level_sites_known_but_not_runtime_mapped | project_level_bp_capable_but_not_locality_bound | This species now has tracked mapped locality rows and can act as direct atlas evidence with explicit locality caveats. |
| Capra hircus | direct | increases_confidence | paper_pinned_core | 3 | mapped_locality_points | mapped_locality_points_with_partial_chronology | This species now has tracked mapped locality rows and can act as direct atlas evidence with explicit locality caveats.; Some mapped animal leads remain non-Nordic or comparator context and should not be flattened into Nordic domestication claims. |
| Equus asinus | contextual | suggestive_only | comparator_only | 0 | project_level_geography_requires_manual_review | project_level_chronology_without_locality_alignment | This species contributes as contextual review evidence because the runtime owns curated projects and studies, not mapped sample rows.; Atlas proximity must not be read as co-localized animal evidence until species-owned locality rows exist.; Non-human geography is still project-level or withheld, so map-level locality claims would overstate the data. |
| Equus caballus | direct | increases_confidence | archive_verified_needs_paper_pinning | 4 | mapped_locality_points | mapped_locality_bp_windows_available | This species now has tracked mapped locality rows and can act as direct atlas evidence with explicit locality caveats.; Some mapped animal leads remain non-Nordic or comparator context and should not be flattened into Nordic domestication claims. |
| Felis catus | direct | increases_confidence | paper_pinned_core | 2 | mapped_locality_points | mapped_locality_points_with_partial_chronology | This species now has tracked mapped locality rows and can act as direct atlas evidence with explicit locality caveats.; Some mapped animal leads remain non-Nordic or comparator context and should not be flattened into Nordic domestication claims. |
| Gallus gallus domesticus | too_weak | refused | reject_or_out_of_scope | 0 | no_curated_nonhuman_geography | no_curated_nonhuman_chronology | This species remains too weak for atlas contribution because curation or archive proof is still incomplete. |
| Meleagris gallopavo | too_weak | refused | reject_or_out_of_scope | 0 | no_curated_nonhuman_geography | no_curated_nonhuman_chronology | This species remains too weak for atlas contribution because curation or archive proof is still incomplete. |
| Oryctolagus cuniculus | too_weak | refused | reject_or_out_of_scope | 0 | no_curated_nonhuman_geography | no_curated_nonhuman_chronology | This species remains too weak for atlas contribution because curation or archive proof is still incomplete. |
| Ovis aries | direct | increases_confidence | archive_verified_needs_paper_pinning | 3 | mapped_locality_points_with_mixed_precision | mapped_locality_bp_windows_available | This species now has tracked mapped locality rows and can act as direct atlas evidence with explicit locality caveats. |
| Rangifer tarandus | direct | increases_confidence | comparator_only | 0 | project_level_geography_requires_manual_review | project_level_chronology_without_locality_alignment | This species now has tracked mapped locality rows and can act as direct atlas evidence with explicit locality caveats. |
| Sus scrofa domesticus | direct | increases_confidence | archive_verified_needs_paper_pinning | 1 | mapped_locality_points_with_mixed_precision | mapped_locality_bp_windows_available | This species now has tracked mapped locality rows and can act as direct atlas evidence with explicit locality caveats. |

## Country Evidence Profiles

| Country | Evidence posture | Human localities | Human samples | Mapped animal species | Mapped animal localities | Unmapped animal context | Too weak animal species | Caution |
| --- | --- | ---: | ---: | --- | ---: | --- | --- | --- |
| Sweden | human_direct_plus_mapped_animal_direct | 77 | 416 | Bos taurus, Ovis aries | 3 | Equus asinus | Anas platyrhynchos domesticus, Bos indicus, Gallus gallus domesticus, Meleagris gallopavo, Oryctolagus cuniculus | Mapped animal localities can now appear in the atlas, but many remain approximate, regional, comparator-only, or not country-resolved. Do not read this profile as excavation-grade support without the popup caveats. |
| Norway | human_direct_plus_unmapped_animal_context | 69 | 130 | none | 0 | Equus asinus | Anas platyrhynchos domesticus, Bos indicus, Gallus gallus domesticus, Meleagris gallopavo, Oryctolagus cuniculus | Animal aDNA remains atlas-wide unmapped context unless species-owned locality rows exist. This country profile must not be read as country-assigned animal support. |
| Finland | human_direct_plus_mapped_animal_direct | 6 | 32 | Ovis aries | 1 | Equus asinus | Anas platyrhynchos domesticus, Bos indicus, Gallus gallus domesticus, Meleagris gallopavo, Oryctolagus cuniculus | Mapped animal localities can now appear in the atlas, but many remain approximate, regional, comparator-only, or not country-resolved. Do not read this profile as excavation-grade support without the popup caveats. |
| Denmark | human_direct_plus_mapped_animal_direct | 295 | 653 | Bos taurus, Sus scrofa domesticus | 4 | Equus asinus | Anas platyrhynchos domesticus, Bos indicus, Gallus gallus domesticus, Meleagris gallopavo, Oryctolagus cuniculus | Mapped animal localities can now appear in the atlas, but many remain approximate, regional, comparator-only, or not country-resolved. Do not read this profile as excavation-grade support without the popup caveats. |

## Refusals

| Subject | Reason | Detail |
| --- | --- | --- |
| Anas platyrhynchos domesticus | species_support_too_thin_for_atlas_promotion | Current curation and archive evidence are not strong enough to count as atlas support. |
| Bos indicus | species_support_too_thin_for_atlas_promotion | Current curation and archive evidence are not strong enough to count as atlas support. |
| Bos taurus | mapped_animal_geography_requires_caution | Mapped animal localities remain approximate, inferred, or regional and must keep their visible caveat warnings. |
| Camelus dromedarius | mapped_animal_chronology_requires_caution | Mapped animal localities exist, but their chronology remains too partial or mixed to support strong time-alignment claims. |
| Camelus dromedarius | mapped_animal_geography_requires_caution | Mapped animal localities remain approximate, inferred, or regional and must keep their visible caveat warnings. |
| Canis lupus familiaris | mapped_animal_chronology_requires_caution | Mapped animal localities exist, but their chronology remains too partial or mixed to support strong time-alignment claims. |
| Canis lupus familiaris | mapped_animal_geography_requires_caution | Mapped animal localities remain approximate, inferred, or regional and must keep their visible caveat warnings. |
| Capra hircus | mapped_animal_chronology_requires_caution | Mapped animal localities exist, but their chronology remains too partial or mixed to support strong time-alignment claims. |
| Equus asinus | atlas_proximity_is_not_locality_evidence | Curated animal project support cannot be promoted to mapped locality evidence without species-owned sample or locality records. |
| Felis catus | mapped_animal_chronology_requires_caution | Mapped animal localities exist, but their chronology remains too partial or mixed to support strong time-alignment claims. |
| Gallus gallus domesticus | species_support_too_thin_for_atlas_promotion | Current curation and archive evidence are not strong enough to count as atlas support. |
| Meleagris gallopavo | species_support_too_thin_for_atlas_promotion | Current curation and archive evidence are not strong enough to count as atlas support. |
| Oryctolagus cuniculus | species_support_too_thin_for_atlas_promotion | Current curation and archive evidence are not strong enough to count as atlas support. |
| Ovis aries | mapped_animal_geography_requires_caution | Mapped animal localities remain approximate, inferred, or regional and must keep their visible caveat warnings. |
| Rangifer tarandus | mapped_animal_chronology_requires_caution | Mapped animal localities exist, but their chronology remains too partial or mixed to support strong time-alignment claims. |
| Rangifer tarandus | mapped_animal_geography_requires_caution | Mapped animal localities remain approximate, inferred, or regional and must keep their visible caveat warnings. |
| Sus scrofa domesticus | mapped_animal_geography_requires_caution | Mapped animal localities remain approximate, inferred, or regional and must keep their visible caveat warnings. |


<!-- scientific-account-route:begin -->
## Scientific verification and limits

Cross-domain map/evidence wrapper; country/source entity accounting and explicit ecological/chronological limits remain separate.

**Supported claim.** The retained species-evidence register distinguishes mapped locality evidence, project-level context and too-weak species support across four publication countries.

**Unsupported claim.** A species review contribution labelled direct is not proof that the world map contains a mapped point for that species, nor qualified scientific admission.

**Actual verification performed.** The source-bound three-scope producer at a18530b54 completed in 326.099 s. Independent decoded preservation and all three actual JavaScript index-factory checks passed in 65.517 s aggregate, preserving unrelated science and retained chronology context. Freshly served World Chromium passed 22 source-backed and labelled synthetic temporal cases; this does not qualify general browser behavior, external providers or query latency. World now has 1713 point uses across 15 point layers within 16 layer rows. The retained 16-row species-review register was not rerun. The earlier thirteen-input entity reconciliation at 10bf26d61 confirms 1,481 = 335 mapped + 1,146 excluded in 167 features, with unchanged twelve-ID Nordic subset; country producers and older captures were not rerun. Current entity reconciliation at a1801f5be43845a9d34b0cd09be4607958ba09ac completed in 0.127 s / RSS 43696128 B; 13 inputs, producer, HEAD and index were stable: 1482 source IDs = 335 mapped + 1147 excluded / 167 features. Only BER11_L is added as one excluded source; all old mapped IDs, Nordic 12 IDs, 8 features and false admissions are unchanged. No original country, map, source, chronology or model producer was rerun; previous actuals retain their source epochs.

**Remaining input or review.** Project geography must be resolved to sample-owned locality/chronology and qualified taxonomy/source roles before broad biological interpretation.

**Cause category.** Evidence-role registry with species-level context and heterogeneous mapped capability.

**Consequence.** Camel/dog review labels can remain project-context while their current atlas mapped-point count is 0; the generic contribution rationale cannot override native point membership.

**Precise next acceptance route.** Trace species review and project source identities to actual source-owned locality rows, resolve source-role contradictions, and qualify scientific admission before positive map/biological claims.

**Negative or refused result.** 17 refusals and too-weak species remain; wild/progenitor cattle and mixed source taxonomies cannot be flattened into domesticated-core confidence.

**Matched denominator.** Sixteen species-review rows across four country profiles remain the retained register. The current linked map has six mapped animal species, 167 locality features and 335 mapped source records, not sixteen mapped species or sixty-four independent biological populations.

- [Retained qualification evidence: docs/report/world/world_evidence_surface.json](world_evidence_surface.json) (SHA-256 `2070f4b89c44bcbab8ca72f9b3bb6a09e214205062af4aba6c8ae34c0b14a27a`).

- [Retained qualification evidence: reports/science/animal-entity-capability/report.json](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/animal-entity-capability/report.json) (SHA-256 `2c7807f58aa96ce33426817d9907fb89ea1b4c5f96854175fdf0ee75a070bc60`).

- [Canonical scientific account: reports/science/country-evidence-status.md](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/country-evidence-status.md).

- [Canonical scientific account: reports/science/source-cohorts.md](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/source-cohorts.md).

- [Canonical scientific account: reports/science/animal-entity-capability/README.md](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/animal-entity-capability/README.md).

JSON and CSV retain their domain source and numerical manifests; a reading route does not rerun those producers. PDF exports retain their export inventory and source pins and must be regenerated when their canonical account changes.
<!-- scientific-account-route:end -->
