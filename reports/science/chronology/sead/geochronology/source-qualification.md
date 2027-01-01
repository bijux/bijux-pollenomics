# Retained SEAD geochronology uncertainty

The retained `sead-full-evidence-39bfff6a-ce80714e` acquisition contains 87
geochronology rows with distinct native `geochron_id` values. The checked
`tbl_geochronology.json` has SHA-256
`2d702ed777d0a5586e0d8d0c3e5a481516c844029023170797fad0a93920659f`;
`tbl_dating_uncertainty.json` has SHA-256
`c26d76957028ac747fa26b77c0af6d038cbda10ed08599430f1f0f1a97d33503`.
The source-bound regression check joins every non-null uncertainty identifier to
its definition and accounts for the following source fields:

| Source uncertainty | Rows | Source description |
| --- | ---: | --- |
| No identifier | 30 | No linked uncertainty definition |
| `Ca.` | 43 | Approximate, with unspecified or unquantifiable errors |
| `>` | 12 | Youngest possible sample age, often open ended |
| `?` | 2 | Dating is disputable |

Eleven rows lack both reported error values; among the remaining 76 rows,
three report unequal older and younger errors. The bounded projection does not
turn missing errors or `>` limits into closed source-unit intervals. This
account describes native records and source definitions; it does not establish
error units, confidence levels, sample-material provenance, a calibration
curve, or a probability law. A source-unit interval is not a calibrated
calendar interval. These questions remain open for
[#1647](https://github.com/bijux/bijux-pollenomics/issues/1647).


<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The pinned acquisition has 87 distinct native geochronology records and the listed uncertainty-reference and error-field counts.

**Unsupported claim.** The count and qualifiers do not establish calibration, source error confidence, material provenance or a calendar probability law.

**Actual verification performed.** A source-byte-pinned test joined all non-null uncertainty references, checked record identities and error counts, and exercised bounded projection refusals for missing errors and greater-than limits.

**Remaining input or review.** Source authority is required to interpret error semantics, material and calibration choices. Resolver: SEAD source and chronology maintainers Reopen when: An authoritative source interpretation and applicable calibration inputs are available

**Cause category.** Source qualification and numerical projection

**Consequence.** One-sided limits and absent errors are not converted into closed source intervals by the bounded projection.

**Precise next acceptance route.** Resolve provider semantics and material provenance before specifying any calibrated probability or temporal event support.

**Negative or refused result.** Eleven missing-error records and twelve greater-than records fail the respective bounded interval checks; these groups can overlap.

**Matched denominator.** 87 native records, with 30 null, 43 approximate, 12 greater-than and 2 disputable uncertainty references.

Retained evidence: [data/sead/raw/acquisitions/sead-full-evidence-39bfff6a-ce80714e/payloads/tbl_geochronology.json](../../../../../data/sead/raw/acquisitions/sead-full-evidence-39bfff6a-ce80714e/payloads/tbl_geochronology.json), [data/sead/raw/acquisitions/sead-full-evidence-39bfff6a-ce80714e/payloads/tbl_dating_uncertainty.json](../../../../../data/sead/raw/acquisitions/sead-full-evidence-39bfff6a-ce80714e/payloads/tbl_dating_uncertainty.json).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->
