# Conditional temporal pooling in LOVE

For compatible subwindows, the first estimand applies LOVE to the summed pollen
counts. The second averages the separate subwindow LOVE results using declared
time-duration weights. These are comparable only for the same physical target,
taxon definitions, regional input, geometry and model parameters, with temporal
and count support for each subwindow. Neither a window label nor a shared site
name establishes those conditions. The input-pooling decision belongs with
[#2139](https://github.com/bijux/bijux-pollenomics/issues/2139); local Swedish
reconstruction inputs belong with [#2130](https://github.com/bijux/bijux-pollenomics/issues/2130).

The private control uses invented pollen counts and the bundled LOVE example's
parameters and rings. Constant composition agrees even with unequal count effort;
a changing composition gives a different result. Count effort is approximately
4:1 while the duration weights are 1:1, so this difference combines weighting
and the inversion response. It is not a field validation. The synthetic time
windows are external duration labels; the bundled LOVE input uses a dummy age
label of 1.0 for each inversion, not an observed or fitted sample age. The open
component is only synthetic non-Secale Gras plus Secale, not an admitted Swedish
open-land definition. Excluding Secale from the synthetic Gras category and using
the bundled Gras PPE as its response are assumptions, not verified properties
of the original example or any real source taxonomy.
The table preserves source-raw signed outputs; no negative result is repaired.
Insufficient synthetic counts and unsupported chronology refuse calculation.

The retained source frame contains 98 assigned Swedish sites and 5,764 samples,
with 162 country-unassigned samples separate. Fresh count and chronology use is
assessed for this private purpose. Its 25-window roster records each supplied
site-window as **not assessed** because this request does not supply an approved
chronology, compatible pooled counts, denominator, regional input and shared
LOVE parameters. The roster also lists source-point sample and dataset/unit/model
owners under the historical point-window convention, and the source denominator
and pooling dispositions; these are conditional evidence, not selected ages or
an approved pooled input. It does not assert that every possible Swedish
comparison is ineligible or turn missing results into zero. A source point or
source-use permission is not model or chronology approval.

## Private reproduction

With the locked developer, source-register and LOVE dependencies installed,
set the following variables to the retained, authorized inputs and choose an
absent destination below `artifacts/`:

```sh
uv run --package bijux-pollenomics-dev --extra source-register python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.temporal_pooling.publication \
  --repository . --output artifacts/swedish-temporal-pooling \
  --raw "$RAW_ROOT" --relational "$NORMALIZED_ROOT" \
  --register "$REGISTER" --register-sha256 "$REGISTER_SHA256" \
  --screen "$SCREEN" --policy "$NEOTOMA_POLICY" \
  --capture-receipt "$PUBLIC_CAPTURE" --capture-sha256 "$PUBLIC_CAPTURE_SHA256" \
  --responses "$PUBLIC_RESPONSES" --historical-records "$HISTORICAL_RECORDS"
```

The private bundle records the source authorities, input identities, window
roster, synthetic input and parameter identities, comparison table and figure.
Its source-use decision permits the stated internal analysis and private
derivative only; it does not grant public release. The command accepts no
reviewer-decision input and is suitable only when no applicable reviewer
decisions exist. Where decisions exist, use the programmatic source-use boundary
with its verifier before calculation. Source identity and a clean checkout do
not establish original acquisition or scientific admission.

## Internal native-aliquot pooling diagnostics

The [retained five-core chronology account](../swedish-native-chronology-contrast/README.md)
supplies paired named point chronologies and literal Betula and Poaceae
counts. The diagnostics reconcile each retained aliquot and chronology
membership against a fresh temporal-pooling source-use assessment. They
keep the count pool, equal-aliquot average and dominant-aliquot removal
on the same native core, chronology, window and two-taxon panel. The
products include a count-weighted effective age and the effective number
of aliquots, defined as the squared sum of the panel counts divided by
the sum of their squares. A single contributor exceeding half the panel
counts is flagged. If largest counts tie, the lowest native sample ID
defines the removal and all tied IDs remain visible.

An empty panel or removal of the only contributor leaves the associated
fraction unavailable. The [count balance](../../source-relations/neotoma/swedish-count-balance/README.md)
retains the unresolved original terrestrial pollen sum and supplementary
scan conventions. The two-taxon fractions have no terrestrial or cereal
interpretation. Count-weighted ages retain the named point support and
give no time-duration weighting. The national window allocation and the
regional and local model requests have separate requirements.

Use the same source-register, screen and authority inputs as above. Set
`CHRONOLOGY_SOURCE` to the authorized ten-file packet from the retained
chronology account. The producer writes `pooled-counts.parquet`,
`sample-dispositions.parquet`, `dominance.svg` and a manifest. Run the
same command with `verify` in place of `publish` to reopen the products
and compare their content with the source. These peers stay private.

```sh
uv run --frozen --package bijux-pollenomics-dev --extra source-register \
  python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.temporal_pooling.aliquots.products publish \
  --repository . --output artifacts/swedish-native-aliquot-pooling \
  --chronology-source "$CHRONOLOGY_SOURCE" \
  --raw "$RAW_ROOT" --relational "$NORMALIZED_ROOT" \
  --register "$REGISTER" --register-sha256 "$REGISTER_SHA256" \
  --screen "$SCREEN" --policy "$NEOTOMA_POLICY" \
  --capture-receipt "$PUBLIC_CAPTURE" --capture-sha256 "$PUBLIC_CAPTURE_SHA256" \
  --responses "$PUBLIC_RESPONSES" --historical-records "$HISTORICAL_RECORDS"
```


<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** Under the declared synthetic inputs, pooling counts before LOVE and averaging separate results agree for constant composition and differ in the stated changing-composition control. The internal native-aliquot diagnostic estimates the influence of sample count effort inside the retained two-taxon windows.

**Unsupported claim.** The synthetic example does not establish a real Swedish open-land definition, a qualified chronology, a pooled observation or field validation.

**Actual verification performed.** The synthetic producer records scoped source-use decisions and evaluates the declared comparison. The native producer reopens the retained chronology support and checks the matched count and age owners in its purpose-specific source review.

**Remaining input or review.** Approved chronology, compatible pooled counts, denominator, regional input and shared LOVE parameters are not supplied. Resolver: chronology, source and model reviewers. Reopen when: those inputs are qualified for a common target and temporal support.

**Cause category.** data|model assumptions|comparability

**Consequence.** Source points and permissions cannot be converted into selected ages, zero observations or approved reconstruction inputs.

**Precise next acceptance route.** Qualify the shared physical target, source taxonomy, chronology, count support and common regional and local model parameters before comparing real pooled estimates.

**Negative or refused result.** Supplied site-windows remain not assessed for pooled reconstruction; unsupported chronology and insufficient synthetic counts refuse calculation.

**Matched denominator.** The retained frame contains 98 assigned Swedish sites and 5,764 samples, with 162 country-unassigned samples separate; the roster uses 25 declared windows.

Retained evidence: [private producer](https://github.com/bijux/bijux-pollenomics/blob/main/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/temporal_pooling/publication.py), [observed source profiles](../swedish-observed-site-profiles/README.md), [count balance](../../source-relations/neotoma/swedish-count-balance/README.md).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->
