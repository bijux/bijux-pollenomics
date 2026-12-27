# Swedish dating-control provenance

This account traces source dating-control occurrences across the registered Neotoma dataset and sample owners. A repeated native assay identifier is evidence of a shared source identifier, not two independent confirmations. Different documented measurements require distinct laboratory identifiers, reported ages and depths, dating type and dated material; they do not establish independent materials, laboratory processes or calibrations. Missing and conflicting source identities remain unresolved.

The private review relates each available source model to the existing [native chronology contrast](../../../pollen-reconstruction/swedish-native-chronology-contrast/README.md) where its dataset, collection unit and model agree. The contrast is conditional on the retained source and model conventions; absent contrast evidence is unavailable, not zero. Shared controls do not quantify uncertainty reduction. [Sample-window consequences](https://github.com/bijux/bijux-pollenomics/issues/2117) remain a separate scientific task.

The retained reviewed source frame contains 106 registered datasets and 5,926 samples, of which 5,764 are Sweden-assigned and 162 have unresolved country. The private source-authorized review accounts for available model and control occurrences and separately identifies reused and unresolved assay identities. It connects matching models to the retained contrast and reports unavailable profile comparisons. This is a source-frame review, not national completeness or scientific chronology admission. The retained source inventory is reconciled locally; original HTTP acquisition custody is not asserted.

A minimum or maximum paired cereal outcome requires a justified physical-core identity and a finite set of jointly admissible choices respecting shared controls. Those choices are not established by the source graph, so the account refuses extrema and witness assignments rather than treating a model ID as an independent core or filling unknown observations with zero.

## Private reproduction

Use a clean checkout with the locked `source-register` extra, a source-qualified register, its pinned retained screen, the corresponding native and relational Neotoma evidence, and the captured public-policy and source-response authority directory. The named source-use purpose is `swedish-dating-control-lineage`. Historical DOI records are assessed separately; permission is checked afresh per dataset. The output must be a previously absent directory under this repository's `artifacts/`.

```sh
python -m bijux_pollenomics_dev.source_completion.neotoma.dating_control_publication \
  --repository "$PWD" --output artifacts/dating-control-review \
  --raw "$NATIVE_DOWNLOADS" --relational "$RELATIONAL_EVIDENCE" \
  --register "$REGISTER" --register-sha256 "$REGISTER_SHA256" \
  --authority "$AUTHORITY_DIRECTORY" --receipt-sha256 "$CAPTURE_RECEIPT_SHA256"
```

The private bundle contains the source-qualified occurrence graph, per-model consequence review, refusal and attribution records, and a SHA-256 product manifest. It is written with private permissions and does not assert original acquisition custody or public-release permission. Read the authority records before downstream use; sharing or redistribution requires its own permissions and attribution review. Native source data and private artifact paths are not published here.
