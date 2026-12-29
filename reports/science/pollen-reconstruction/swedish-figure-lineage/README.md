# Swedish figure lineage

This private account connects selected Swedish result marks to their inputs.
`lineage.jsonl` associates each result ID with its units, support status,
source version and locator. `trace-view.html` links the displayed values to
those records. Missing and refused results carry their source boundary and
have no numeric mark.

The private `reverse-index.json` connects recorded native dataset identities
and their source versions to selected result and mark IDs, including refusal
reasons. Local-comparison entries retain the source-use scopes already checked
by that producer. An unmatched identity is unresolved, not evidence that no
result depends on it. Published-grid records retain unresolved native pollen
contributors. The index does not enumerate every release or withdraw an
existing public route. The local comparison lists experiment-level input
dependencies, not exact per-mark grain membership. The programmatic `lookup`
reauthorizes and verifies the bundle before returning matching source records.
Version 1 bundles remain auditable with their matching source revision and
reader; version 2 uses a new bundle rather than changing an old one.

| Result | Verified lineage | Limit |
| --- | --- | --- |
| Published open-land changes | Paired LandClim cells, publisher rows and the exact numerical CSV and visible SVG mark | Original sample membership behind the publisher cell and a matched KK10 or HYDE comparison are unqualified |
| Bökesjön native pollen | Source dataset, model, selected sample and native taxon cells, including an older Avena-type report and younger unreported cells | Reporting is neither inferred vegetation absence nor an admitted cereal grouping |
| Bökesjön regional REVEALS | Retained request and product, both native sample owners, literal counts, calibrated point ages, parameters and assumed disk | No owner age bounds, joint chronology or regional field validation |
| Bökesjön local LOVE | Fresh private authority and the original local and background point rosters, including a signed inversion outside the simplex | Conditional calculation only. An infeasible inversion has no ecological mark |

The [Bökesjön public source account](../../../../data/neotoma/raw/bokesjon-core-sources/README.md)
gives the Neotoma and European Pollen Database attribution and chronology
references. The [local comparison account](../../../../docs/report/pollen-reconstruction/swedish-local-operator-comparison/README.md)
documents the separate internal source-use boundary.

## Reproduce the private review

Run from the selected checkout with locked developer and LRA dependencies.
The output directory must be new and below `artifacts/`. Use the same checkout
revision and source arguments for verification.

```sh
python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.figure_lineage.release \
  publish --repository "$PWD" --bundle "$PWD/artifacts/swedish-figure-lineage"
python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.figure_lineage.release \
  verify --repository "$PWD" --bundle "$PWD/artifacts/swedish-figure-lineage"
```

To include the local comparison, give both commands the six reviewed inputs
`--raw-root`, `--normalized-root`, `--policy`, `--capture-receipt`,
`--trusted-capture-sha256` and `--public-responses`, as documented for the
local comparison. Use the command only when no applicable reviewer decision
must be supplied. The programmatic entrypoint accepts review decisions and
their verifier through `LocalSources` for that case. Without the private
inputs the bundle records the local values as unavailable.

Verification replays the source owners and compares the candidate products
with their independently generated peers. It refuses a stale numerical table
beside a previously issued figure and a changed native owner behind an
unchanged pooled count. The account covers these selected examples. An
exhaustive claim and correction inventory, wider chronology decisions and
public-release permission for the private products remain unresolved.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The selected published grid marks, native pollen rows and conditional reconstruction values resolve to the original source keys and exact peers named by their current readers.

**Unsupported claim.** These traces do not establish original sample membership behind publisher grids, national model admission, vegetation accuracy or public use of private records.

**Actual verification performed.** The LandClim chart and numerical peers were replayed. A same-latitude grid swap preserved totals while changing data behind the original chart. Native owner, layer and unit substitutions were rejected during independent readback.

**Remaining input or review.** Original pollen membership behind publisher grids, chronology applicability, source-use review and correction lineage are unresolved. Resolver: source-custody and scientific reviewers. Reopen when: the original contributor manifests and qualified review of the affected claims are available.

**Cause category.** data|comparability|qualified review

**Consequence.** Interpret each mark and missing result using its own evidence boundary and stated units.

**Precise next acceptance route.** Link the retained publisher input cohort and approved chronology and use decisions to the affected product, then rerun the independent reader on that complete scope.

**Negative or refused result.** A younger unreported Avena-type cell has no measured zero. The infeasible signed local inversion has no ecological value.

**Matched denominator.** The published comparison has 25 paired source cells. The traced regional request uses 375 selected grains from two native samples with 1,070 total literal pollen grains.

Retained evidence: [LandClim comparison](../../swedish-landscape-history/land-use-comparison/README.md) and [regional request comparison](../swedish-regional-comparison/README.md).
<!-- scientific-verification-and-limits:end -->
