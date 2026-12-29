# Selection loss in the Swedish pollen source frame

The private attrition review starts with the frozen Neotoma register. It
keeps the 98 Sweden-assigned source sites and 5,764 samples separate from
three country-unassigned sites and 162 samples. Each transition retains the
same initial registered denominator, including the 21 Swedish sites with no
preliminary screen candidate. Native sample membership is counted by sample
ID and source site by site ID. A site with several collection units enters its
site stratum once.

| Latitude band | Registered sites | Preliminary screen | Historical paired sites |
| --- | ---: | ---: | ---: |
| 55–58° N | 65 | 50 | 25 |
| 58–61° N | 17 | 13 | 4 |
| 61–64° N | 8 | 8 | 4 |
| 64–67° N | 3 | 1 | 1 |
| At or north of 67° N | 5 | 5 | 5 |

The preliminary screen retains 5,011 Swedish samples at 77 sites. The
historical source-point comparison has 354 distinct samples at 39 sites,
using pairs within one retained native chronology. This is a separate
historical support definition with source ages that remain unapproved. All
five northern paired sites have neither positive historical endpoint under
that lookup. Requiring both endpoints positive would retain only 26 of 39
paired sites and remove the entire northern stratum despite existing source
support. The diagnostic keeps those original rows and values. An unreported
historical channel is not a measured zero.

All registered sites retain the native-depth route. Native-depth observations,
conditionally paired source records and fitted model results are separate
stages. The retained national run records its dated observation, regional and
local model requests as unattempted when prerequisites are missing. Those
requests supply no observed model failures. There is no national parameter
coverage assessment on this exact roster. Original counting effort is
unavailable in this review. A source deposit label is metadata, and does not
establish a physical lake, bog or reconstruction receptor.

## Reproduce the private review

The developer command rechecks the consented source-profile inputs, replays
the established historical endpoint reader and opens the retained national
run with its usual verifier. Supply the original trusted manifest digests and
private directories, the frozen register, raw and normalized Neotoma inputs
and the retained source-use inputs documented in the [national run](../../../../docs/report/pollen-reconstruction/swedish-national-execution/README.md).
The [depositional context](../../../../docs/report/pollen-reconstruction/swedish-depositional-context/README.md)
input supplies original collection-unit labels under its private review scope.
The command is appropriate when no applicable reviewer decision must be
supplied. Programmatic inputs accept verifier-backed reviewer records.

Use the locked developer environment with the `source-register` extra. Both
commands take the same source arguments and a private bundle below
`artifacts/`. `publish` requires an absent destination; `verify` replays the
inputs and checks `selection-loss.csv`, `attrition-map.svg` and the private
site evidence. The figure is a schematic band view without precise
coordinates. If an archived national bundle was deduplicated with hardlinks,
materialize ordinary, hash-identical files into a private input directory
before invoking its unchanged reader.

```sh
python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.selection_loss.release \
  publish --repository "$PWD" --bundle "$PWD/artifacts/swedish-selection-loss" \
  --raw-root "$NEOTOMA_RAW" --normalized-root "$NEOTOMA_RELATIONAL" \
  --register "$REGISTER" --register-sha256 "$REGISTER_SHA256" \
  --retained-screen "$POLLEN_SCREEN" --policy "$NEOTOMA_POLICY" \
  --capture-receipt "$PUBLIC_CAPTURE" --trusted-capture-sha256 "$PUBLIC_CAPTURE_SHA256" \
  --public-responses "$PUBLIC_RESPONSES" --historical-records "$HISTORICAL_RECORDS" \
  --national-release "$NATIONAL_RELEASE" --national-manifest-sha256 "$NATIONAL_SHA256" \
  --depositional-review "$DEPOSITIONAL_REVIEW" --depositional-manifest-sha256 "$DEPOSITIONAL_SHA256"
```

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The private review reconciles the recorded source-site and sample rosters by latitude and native depositional labels against the preliminary screen and historical paired support. Missing model prerequisites remain separate from attempted outcomes.

**Unsupported claim.** These source cohorts cannot establish physical Swedish lake representativeness, an effect of model availability on ecological estimates or reconstruction beyond the qualified source evidence.

**Actual verification performed.** The register, existing authorized source owners, historical endpoint reader and exact national product were reconciled. The same-cohort outcome-conditioned diagnostic removes 13 historical paired sites, including all five northern paired sites, without changing source membership or pollen counts.

**Remaining input or review.** Historical chronology selection, count effort, physical basin and national modeling evidence remain unresolved. Resolver: source, chronology and reconstruction reviewers. Reopen when: the same underlying source owners have qualified comparable sample support and assessed models.

**Cause category.** data|comparability|qualified review

**Consequence.** Interpret observed coverage, preliminary data loss and model unavailability separately. The review does not generalize from observed sites to land area.

**Precise next acceptance route.** Continue source-owner and historical time review, reconcile physical receptors against a declared external sampling frame, and compare each genuinely attempted result with the same initial source roster.

**Negative or refused result.** The 21 sites excluded by the necessary first screen remain in the denominator. The both-positive diagnostic loses the entire northern band despite five existing historical pairs. The retained national scientific requests were unattempted.

**Matched denominator.** 98 assigned sites and 5,764 samples, with three unassigned sites and 162 samples separately. The preliminary screen retains 77 assigned sites and 5,011 samples. Historical paired support covers 39 sites and 354 distinct samples.

Retained evidence: [source-screen and chronology account](../../../../docs/report/source-relations/neotoma/swedish-chronology-recovery/README.md) and [historical endpoint account](../../../../docs/report/pollen-reconstruction/swedish-observed-site-profiles/README.md).
<!-- scientific-verification-and-limits:end -->
