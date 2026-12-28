# Bussjösjön pollen panel eligibility

The private review follows the 69 native sample owners of Neotoma dataset
53995, site 28869 and collection unit 39238. The named source chronology 38418
places 66 owners in 21 of the 25 LandClim windows. The four empty windows
remain in the output, and the three negative-age owners remain in the native
roster outside the grid. These are point memberships in a retained source
model. Historical age applicability remains unresolved.

The review separates all literal reported pollen NISP, counts routed to a
conditional parameter panel and reported counts outside that panel. In
`[0,100)` cal BP1950 the two source owners report 1,838 grains. The literal
parameter panel retains 139, the major and shared-birch panels each retain
998, and the large-grass sensitivity panel retains 1,018. The last leaves 820
reported grains outside its panel, including 97 native `Secale` and 38
`Hordeum-type`. Its 20 `Cerealia-t` grains are the declared transfer of
`Poaceae undiff. (>40 µm)`. Literal `Poaceae` is unreported in both owners;
the conditional small-grass transfer supplies no literal Betula–Poaceae pair.

The `missing-taxa.svg` bars report mapped and excluded shares of the literal
native NISP. `panel-eligibility.parquet` retains the exact sample roster and
native-parameter routes, with explicit zeros and unreported cells counted
separately. Empty window counts are null. `source-support.json` preserves the
sample owners, authority, exact input editions and grouping-order diagnostics.
These products remain private. All four conditional scopes leave full Open
Land, cereals, their difference and a terrestrial denominator unqualified.

## Reproduce the review

The locked developer environment needs the `source-register` extra. Supply the
retained Neotoma raw and relational roots, reviewed policy, independently
pinned public capture and actual Bussjösjön public response. Start with an absent
bundle path under `artifacts/`. Use `verify` in place of `publish` to replay the
original owners and check all products. Use `trace --panel ... --window ...`
with the same inputs to inspect a verified window, including an empty one.
The command is appropriate when no applicable source-use reviewer decision
must be supplied. The programmatic inputs accept reviewer records and their
verifier for that case.

```sh
python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.panel_eligibility.release \
  publish --repository "$PWD" --bundle "$PWD/artifacts/bussjosjon-panel-eligibility" \
  --raw-root "$NEOTOMA_RAW" --normalized-root "$NEOTOMA_RELATIONAL" \
  --policy "$NEOTOMA_POLICY" --capture "$PUBLIC_CAPTURE" \
  --trusted-capture-sha256 "$PUBLIC_CAPTURE_SHA256" --response "$BUS_DATASET_RESPONSE"
```

The [Bussjösjön source account](../bussjosjon-point-reveals/README.md) records
the Neotoma, European Pollen Database and Joachim Regnéll attribution and
DOIs. The retained [parameter-transfer report](../../../../docs/report/pollen-reconstruction/swedish-parameter-transfer-scenarios/README.md)
and [reference comparison](../swedish-ppe-reference-conversion/README.md)
preserve the four transfer profiles and PANGAEA.937075 edition. No new
reconstruction or physical model is fitted here.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** Every Bussjösjön slot retains its exact native source roster and reported, conditionally mapped and excluded count support under the four sourced panels.

**Unsupported claim.** The count fractions do not establish whole vegetation cover, a measured cereal absence, a terrestrial denominator or suitability for national LRA.

**Actual verification performed.** The private reader revalidated the count and chronology scopes and reconciled all 84 occupied panel-window records to the retained comparison. The equal-pooled-count Plantago and large-grass route swap was refused. Correcting separately and using a common response agreed in the equal-response control; the five actual retained unequal responses gave different hypothetical grouped fractions.

**Remaining input or review.** Swedish-wide age approval, taxonomy, count reporting and denominator decisions remain unresolved. Resolver: source, chronology and reconstruction reviewers. Reopen when: the affected windows have source-qualified measurement, taxonomy, parameter and chronology decisions.

**Cause category.** data|comparability|qualified review

**Consequence.** Interpret this as a source-coverage audit of conditional panel alternatives.

**Precise next acceptance route.** Verify compatible taxon coverage and counting effort, then add a source-qualified measurement and parameter panel to the same window and show which ecological components it identifies.

**Negative or refused result.** Four slots lack a source owner; recent literal Poaceae is unreported. The retained large-grass proxy does not absorb the excluded named cereal-related observations.

**Matched denominator.** One core with 69 native source owners, 66 conditional point memberships, 25 windows and four transfer profiles. Recent support is 1,838 reported literal NISP across two owners.

Retained evidence: [Bussjösjön source request](../bussjosjon-point-reveals/product/request.json) and [retained four-panel comparison](../../../../docs/report/pollen-reconstruction/swedish-parameter-transfer-scenarios/report.json).
<!-- scientific-verification-and-limits:end -->
