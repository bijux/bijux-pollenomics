# Temporal support for Swedish land-use comparison

The [numerical inventory](eligibility.json) retains all 650 grid-window requests in the published 26-grid pollen-reconstruction frame. It records the modeled pollen values or their original refusal, the count of native KK10 integer labels inside each half-open BP window, and an explicit refusal of unmatched KK10 and HYDE window means. Coordinates and source hashes permit the frame to be traced to the maintained histories and native-source receipts. This is a regression frame, not a census of Swedish sites.

Among 416 requests with every integer label present in the native 100–8000 BP axis, 400 have a numeric pollen reconstruction, 15 have no data and one is invalid. Another 26 requests cover 7700–8200 BP: each has 301 of 500 requested integer labels, including the 8000 BP point. The remaining 208 contain no source labels, including all 0–100 BP windows. Label counts do not establish time duration, data validity at a grid cell, spatial overlap or interval means. The one invalid pollen row is grid 1336 at 350–700 BP. Pollen-only values remain available where their own source admits them.

The native KK10 receipt identifies the inspected PANGAEA 871369 original release and its locally hashed source bytes. Its source series contains annual **point labels**, from 8000 to 100 BP, referenced to 1950; 100 BP corresponds to 1850 CE. Adjacent half-open windows assign the 100 BP point to [100,350), not [0,100). Historical BCE/CE conversion requires an explicit era and rejects year zero. The precise duration represented by each native label, ancient label semantics, the spatial aggregation and coastal land mask remain unresolved. There is no assumed later KK10 continuation.

Two numerical companions reproduce the retained real-reader source receipts: at 63.0417° N, 18.0417° E, the equal-weight point-label means are 0.11215239716679205 for [100,350) and 0.10730828300345041 for [350,700). They use 250 and 350 actual source values respectively, reject missing points, and make no claim that a label represents an annual interval or matches a published pollen grid. Their source, native index, packed sums and reader identities are included in the inventory. These isolated checks are not matched reconstructions.

HYDE is refused for every row: the current account does not resolve exact release identity, rights, calendar correspondence, endpoint and zero-AD ambiguity. A 365-day calendar decoder does not settle those questions. Linear interpolation, a maximum gap and extrapolation refusal are exercised only as explicit synthetic assumptions; they are not applied to an unqualified HYDE source. Missing unit-fraction exposure bounds likewise require justified year durations and weights and are not asserted for the native KK10 point labels.

The [source-ancestry account](../../pollen-reconstruction/swedish-land-use-lineage/README.md) records the still-unresolved relationships between LandClim and both native KK10 and HYDE. Each numerical row carries these decisions; an independent-validation request is refused unless lineage and matched spatial and temporal support are established. The 650-request frame contains zero verified untouched validation rows: this does not imply that each row was used in training.

The temporal controls exercise the 1850 boundary and adjacent historical years, a 250-year synthetic step averaging 0.12, missing annual values, a linearly interpolated ramp averaging 0.5, interpolation gap and extrapolation refusal, and the conditional [0.20, 0.40] bound for 80% exposure at 0.25. These controls validate the stated arithmetic, not the applicability of those assumptions to a real source.

To replay the source-bound table from the repository root:

```sh
PYTHONPATH=packages/bijux-pollenomics-dev/src:packages/bijux-pollenomics/src \
  python -m bijux_pollenomics_dev.source_completion.land_use.temporal_inventory \
  --repository "$PWD" > artifacts/temporal-support/eligibility.json
```

Create the output directory first. The producer checks the frozen history, KK10 and HYDE account identities, per-grid history values and their owning calculation modules before returning results. Current physical model matching and source rights decisions remain prerequisites for the comparison in #2188; source release resolution remains open in #1865 and #1098.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The frozen frame has 650 grid-window requests, and the admitted KK10 axis supplies the stated integer-label counts. The two native examples are equal-weight summaries of the retained source points at one cell.

**Unsupported claim.** Label coverage does not establish annual interval means, matched spatial support, historical land-use truth, HYDE admissibility or national coverage.

**Actual verification performed.** Frozen source receipts and per-grid values are replayed against their hashes and source records; the conditional arithmetic is checked against step, ramp, missing-value and boundary controls.

**Remaining input or review.** Source interval meaning, spatial and coastal matching, and HYDE release, rights and calendar alignment remain unresolved. Resolver: source and geometry custodians. Reopen when: admitted source and spatial evidence supports the corresponding comparison.

**Cause category.** data|comparability|qualified review

**Consequence.** A model mean or trend cannot be inferred for an unmatched pollen window from label counts alone.

**Precise next acceptance route.** Qualify temporal interval semantics and physical support before computing matched model comparisons; reconcile the HYDE source release separately.

**Negative or refused result.** All unmatched model means remain unavailable; a point observation is not promoted into a complete interval.

**Matched denominator.** 650 published grid-window requests; 416 have complete integer-label coverage before pollen and physical-model checks. This is not a national site inventory.

Retained evidence: [eligibility inventory](eligibility.json), [native receipt](../kk10-native/native-receipt.json), and [published histories](../cell-histories/receipt.json).
<!-- scientific-verification-and-limits:end -->
