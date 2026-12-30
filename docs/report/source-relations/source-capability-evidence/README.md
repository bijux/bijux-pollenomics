# Source capability evidence review

The [retained review](report.json) records 11 source families across 17
capability dimensions, for 187 source–dimension rows. Its input manifest names
the source capability contract and materialization audit, and records the
byte length and SHA-256 of those inputs and the present evidence files.
The recorded rows describe that retained evidence state.

The matrix contains 68 supported, 58 partial, and 61 unsupported capability cells. Separately, 73 cells have complete materialization, four partial, 49 missing, and 61 not applicable. The report hashes all 74 distinct present evidence files and explicitly lists 30 distinct missing paths. Human review remains required for 126 rows. Presence and matching the retained digest are separate checks. Neither establishes source rights or scientific admission.

The producer refuses incomplete or duplicated source–dimension rows, a difference between declared support and audit support, changed evidence presence, invalid count metrics, disagreement with a same-named source-stage metric, and paths escaping the repository. Source support and evidence presence remain independent. Country coverage, transformation lineage, publication language, and source-specific scientific review are governed by their separate source and country ledgers; this review does not replace them.

The producer marks a `taxon_identity` cell declared unsupported by its source contract with `not_provided_by_source`. This reason describes source-native taxon availability; broad land-use categories do not become taxa. A supported or partially supported source with missing repository evidence retains its missing materialization state instead. Null source taxa, unmapped concepts, support states, coverage counts, and human-review requirements retain their separate meanings.

## Verify retained bytes or audit the current checkout

To verify the recorded identities:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m \
  bijux_pollenomics_dev.source_completion.capability_evidence \
  --repository . \
  --verify-retained docs/report/source-relations/source-capability-evidence/report.json
```

The comparison returns a nonzero status for changed files, missing expected
files or newly present files. For the retained report, use the repository tree at
[`c95af0e83`](https://github.com/bijux/bijux-pollenomics/tree/c95af0e837d32a746dab1c71ed73a770511c73be). To examine current
drift, run it against the current checkout and retain the differences. A
present file with different bytes is reported as changed, including a
same-length replacement.

To derive current evidence identities and test the source-stage contracts,
use `--output artifacts/source-capability-evidence/current.json` in place of
`--verify-retained`. That output describes the supplied checkout. The count of
evidence files measures repository artifacts. For LandClim, reported sites,
grid cells and temporal grid features are three separate coverage units.
For NFI, tract-plot sites and plot-year records are separate from proximity
leads and scientifically admitted records. A retained zero in the admission
field is a review decision, with the source-specific review requirement intact.

<!-- scientific-account-route:begin -->
## Scientific verification and limits

Source-native/context/propagation evidence: source units and eligibility/refusal populations do not become pollen observations or ecological events.

**Supported claim.** The capability review separates declared support, materialization and present evidence bytes for 187 source-dimension cells.

**Unsupported claim.** A present file or complete materialization does not approve semantics, rights, source coverage or scientific admission.

**Actual verification performed.** Two actual ordinary maintained evidence producers returned zero and emitted identical current outputs. Independent comparison verifies all 74 present evidence-file bytes; only four evidence identities/byte counts changed following source chronology corrections. Every support, materialization, missingness and human-review value is unchanged. Old tracked-byte checkers correctly refused the new evidence metadata; no acquisition or scientific source review was performed.

**Remaining input or review.** 126 human review rows and missing/partial supported evidence require source-specific decisions rather than hash stamping.

**Cause category.** Capability support and evidence availability are independent axes.

**Consequence.** Unsupported taxon identity remains not_provided_by_source; missing evidence never becomes an observed zero.

**Precise next acceptance route.** Resolve each source-dimension missing materialization and qualified review requirement independently; rerun this evidence consumer when its declared physical evidence bytes or source capability contracts change.

**Negative or refused result.** 61 unsupported cells/49 missing materializations/30 missing paths retained; scientific admission unchanged.

**Matched denominator.** 11 source families×17 dimensions=187 cells; 68 supported/58 partial/61 unsupported; 73 complete materializations/4 partial/49 missing/61 not applicable; 126 review-required.

- [Retained qualification evidence: docs/report/source-relations/source-capability-evidence/report.json](report.json) (SHA-256 `6d6e1bd14823d292ef8d1a2c990eb40d6af20ecd9309a499473fe1a10f58cde9`).

- [Canonical scientific account: reports/science/source-cohorts.md](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/source-cohorts.md).

JSON and CSV retain their domain source and numerical manifests; a reading route does not rerun those producers. PDF exports retain their export inventory and source pins and must be regenerated when their canonical account changes.
<!-- scientific-account-route:end -->
