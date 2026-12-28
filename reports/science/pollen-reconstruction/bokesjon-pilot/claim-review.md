# Bökesjön three-taxon count and evidence withdrawal

The retained Neotoma dataset 54001 reports **769** Betula / Fraxinus / Ulmus pollen grains for three Bökesjön samples whose reported chronology 38422 point ages fall in [2700, 3200) cal BP.

The [pilot report](README.md#per-sample-contributions-to-the-pooled-window) retains the published three-sample result. This review reopens its source and tests what happens to current support when evidence is withdrawn.

Source bytes at `data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json` (24477671 bytes, SHA-256 `9cdcb2d394bc8ef23bf2b4b5e3f1f3ae5916aae16db71542c58f4b80a2dd1134`) identify the retained edition. The [public core source notice](../../../../data/neotoma/raw/bokesjon-core-sources/README.md) credits Neotoma, the European Pollen Database, Marie-José Gaillard-Lemdahl and Anna-Kari Trondman.

Required evidence is the Bökesjön site/dataset mapping, retained taxon observations, shared chronology, per-sample age assignments and the declared half-open window. Krageholm is contextual.

| Sample | Point age (cal BP) | Betula | Fraxinus | Ulmus | Grains |
| --- | ---: | ---: | ---: | ---: | ---: |
| 552419 | 2723.3 | 207 | 43 | 41 | 291 |
| 552422 | 2960.6 | 119 | 24 | 17 | 160 |
| 552421 | 3078.1 | 244 | 27 | 47 | 318 |

The controls replay only the indicated change on a copy. The original observations and published record remain available. Unresolved eligibility requires reassessment of the complete claim even when the three selected IDs happen to be unchanged.

Birch majority is a separate claim about at least one eligible sample. Each named sample with Betula exceeding half of its three-taxon count is sufficient on its own. All witnesses share the same chronology. The 769-grain claim requires the entire original selection.

| Control | Original claim | Named eligible rows | Grains of named rows | Birch majority support |
| --- | --- | --- | ---: | --- |
| Remove the Krageholm contextual citation | rechecked | 552419, 552422, 552421 | 769 | supported (552419, 552422, 552421) |
| Withdraw sample 552419’s chronology assignment | needs reassessment | 552422, 552421 | 478 | weakened (552422, 552421) |
| Withdraw the outside sample 552418’s assignment | needs reassessment | 552419, 552422, 552421 | 769 | supported (552419, 552422, 552421) |
| Withdraw two selected assignments | needs reassessment | 552421 | 318 | weakened (552421) |
| Withdraw all three selected assignments | needs reassessment | No known eligible rows (eligibility unresolved) | — | no remaining support |
| Withdraw shared chronology 38422 | chronology unavailable | Unavailable | — | chronology unavailable |
| Change the window boundary | incomparable window | 552419, 552422, 552421 | 769 | incomparable window (552419, 552422, 552421) |
| Set all point ages to the excluded upper endpoint | needs reassessment | Assessed empty | — | no remaining support |

The count of **478** applies to the named pair 552422 and 552421. When the shared chronology is unavailable, those two samples still have that observed count and their window eligibility cannot be assessed.

## Conditional formal support

Theorem `Pollenomics.PointWindowCommand.canonicalBatchCheck_sound`. For every accepted canonical witness, the represented rational has a positive denominator, the interval is ordered, and selection holds exactly when its point is inside the half-open interval. Exclusion holds exactly outside it.

Runtime certificate status is **not run**. This status concerns consumption by this report of the original 52-sample age batch. A build, named axiom audit or CI shadow check alone supplies no runtime status. The withdrawal and changed window controls receive no runtime certificate.

The source listing is the retained Neotoma edition and its chronology assignment and point ages are taken as reported. Taxon identity, count arithmetic, source and implementation custody, chronology accuracy, historical membership and vegetation interpretation lie outside the Lean theorem.

The [machine-readable review](claim-review.json) carries exact input identities, eligibility and per-row evidence. When consumed, it also records the checker, proof source, audit and execution receipts.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The pinned public edition reports 769 Betula, Fraxinus and Ulmus grains across the three named point-selected samples.

**Unsupported claim.** Historical sample membership, chronology accuracy or reconstruction of vegetation cover.

**Actual verification performed.** Reopened the complete native point selection and recomputed each selected taxon count. Replayed the controls above. Runtime certificate status is not run.

**Remaining input or review.** The reported ages are point assignments from one chronology and supply no independent age or vegetation validation. Resolver: Neotoma source custodian and independent chronology or vegetation reviewer. Reopen when: A revised source cohort or independent compatible age or vegetation evidence is available.

**Cause category.** assumption|comparability|data

**Consequence.** Preserve the original reported count and state exactly which current eligibility decisions require reassessment.

**Precise next acceptance route.** Run the maintained reader against the reviewed source edition, retaining exact owner, taxon and chronology identities.

**Negative or refused result.** A missing shared chronology makes all window qualification unavailable. An unresolved individual assignment prevents a complete count claim.

**Matched denominator.** 52 point-age owners screened for the original calculation, three selected owners and 769 literal counts within the three-taxon panel.

Retained evidence: [reports/science/pollen-reconstruction/bokesjon-pilot/claim-review.json](claim-review.json).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->
