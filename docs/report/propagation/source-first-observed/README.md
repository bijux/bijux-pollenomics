# Neotoma first-observed source readiness

This screen consumed the native Neotoma relational materialization for sites 12 and
3009 and checked each downloaded site export against the native part digests, row
identities, source snapshot, and reader build. The retained [report](report.json)
contains every source variable and sample cell, both predeclared chronology
profiles, every attempted feature/profile decision, and the verified input digests.
It is a source-readiness result, not an estimated first-observed event or route.

## Denominator and decisions

| Site | Samples | Positive native NISP observations | Variables | Variables reported at every sample |
| --- | ---: | ---: | ---: | ---: |
| Neotoma 12 | 135 | 2,580 | 58 | 2 |
| Neotoma 3009 | 28 | 523 | 70 | 5 |

All 128 source variables were screened under both `native_default` and
`named_calibrated_alternative` chronology profiles: **256 attempts, 256
refusals, zero admitted events, zero public-estimator invocations**. The 14
full-coverage attempts represent seven variables screened twice. An unreported
variable/sample cell is retained as `null`; it is not a zero or a confirmed
absence. NISP values remain native counts with their null source denominators.
The report keeps the site sample universe, both source age claims for every
sample, and one full sample inventory for each site variable. Each attempt
links to that inventory and retains all applicable refusal codes.

Native default age claims at both sites are uncalibrated and `context_only`
(135 and 28 claims). Site 12 has a separately named calibrated alternative
with 131 `comparable` claims and four `refused` claims; site 3009 has 28
`comparable` alternative claims. That alternative is a separate sensitivity,
not a publication chronology selection. Even full-coverage alternative series
have indeterminate adjacent age order where uncertainty intervals overlap.
For example, Betula and Pinus are reported at all 135 samples at site 12,
but their alternate series includes the four refused age claims and overlapping
age intervals. Betula, Pinus, Artemisia, Poaceae, and Cyperaceae are reported
at all 28 samples at site 3009, but alternate age intervals also overlap.

The verified export marks classification `not_accepted`, and the retained
source variable rows supply no accepted taxon-concept mapping. A single native
variable cannot be silently relabeled as
`whole:pollen` to satisfy the public event contract. Every attempt therefore
retains `accepted_taxon_mapping_not_available`; the diagnostic constructs
owned `GovernedSample` inputs only for reported rows with selected age claims
and never passes a fabricated event template to the public estimator. The
refusal counts in `denominators.blocker_counts` count applicable reasons per
attempt, so they overlap.

## Next admissible consumer

Qualify a source variable against an accepted taxon concept and a named,
reviewed chronology policy. Retain source-reported missingness, native NISP
measurement semantics and denominator status, calibrated interval overlap,
and all refused claims. A feature with complete reported observations,
comparable ordered ages, and that approved taxon ownership can then enter the
public first-observed estimator. This report grants no ecological accuracy,
propagation-route, or empirical threshold claim.

The [governed Nordic edge ledger](../governed-edge-ledger/README.md) retains the
16 ordered country reporting bins and original zero-event release evidence. It
keeps the two-site source denominator separate from four-country reporting
topology.

## Which missing observations can change the deepest detection?

With the repository's development package and source data available, run from
the repository root:

```sh
python -m bijux_pollenomics_dev.lra_validation.deepest_pollen .
```

The JSON identifies each native variable, its attainable deepest sample IDs
and source depths, the first reported positive, and earlier unknown sample IDs
that can change that result. It also reports when no detection is possible.
Each candidate also carries a concrete sparse completion witness: the listed
unknown sample IDs are positive and every other unknown cell is zero; reported
positive and zero cells stay unchanged. The report gives the number of unresolved
cells before the first reported positive. Assuming that reported positive is the
true result, each of those cells must be resolved as zero to make it unique;
the conditional Lean theorem establishes uniqueness exactly when none remain.
For each listed predecessor, a hypothetical zero reduces that count by one; a
hypothetical positive becomes the first reported positive while any still-earlier
unknowns remain possible candidates. Neither case changes the retained source. A possible no-detection result has an
empty positive-unknown witness. These are hypothetical completions, not
imputations or observations. With `--checker`, the supplied checker verifies the
whole batch of witnesses for each variable alongside its candidate set.

These are conditional possibilities under independent binary completions of
unreported cells in descending source-depth order. They are not probabilities,
dated events, accepted taxon mappings, or evidence of ecological absence.
To inspect a hypothetical plan in which selected unknown cells resolve to zero,
run the plan command with a trusted compiled `deepest-resolution-plan-checker`:

```sh
python -m bijux_pollenomics_dev.lra_validation.deepest_resolution_plan . \
  --site neotoma:site:12 --variable neotoma:variable:106 \
  --checker /path/to/deepest-resolution-plan-checker
```

Add `--select SAMPLE_ID` once for each unknown cell in the plan. The output
lists the unresolved predecessors and selected cells outside that set, and says
whether the reported positive would be unique under the stated zero outcomes.
Without any selections, the retained example has 127 unresolved predecessors.
A selected unknown is hypothetical; the command does not change the source or
infer its actual value. The checked theorem covers the represented finite plan,
not the source parser, checker executable, chronology or ecological truth.

The diagnostic does not assert a unit for the retained source-depth values.
The command reconstructs the source roster through the native readiness
producer and compares it with retained custody; it does not promote any of the
256 existing readiness refusals. By default it does not execute a Lean checker.
To require acceptance for every decoded variable, pass the path to a trusted
compiled `deepest-detection-checker` using `--checker PATH`. The report records
the number checked and fails without emitting a report if any checker call
rejects. Checker acceptance is conditional on the supplied decoded states; it
does not authenticate the executable, prove the source-to-state mapping, or
establish original source authenticity or independent scientific review.


<!-- scientific-account-route:begin -->
## Scientific verification and limits

Source-native/context/propagation evidence: source units and eligibility/refusal populations do not become pollen observations or ecological events.

**Supported claim.** The retained source-readiness screen preserves all native variables, sample missingness and two explicit chronology profiles for Neotoma sites 12 and 3009, with zero admitted first-observed events.

**Unsupported claim.** It estimates no ecological change time, first appearance, propagation edge, empirical threshold or accepted whole-pollen feature by relabeling a native variable.

**Actual verification performed.** Executed the maintained native readiness CLI against all 14 original Neotoma parts and both current site exports; the independent comparison found exactly two export-digest metadata changes, with every other ordered JSON field and type unchanged. Exact physical historical/current/captured export custody permits only the two named operational shared URLs. All 49 regional guards passed; no source download, accepted event or public-estimator invocation occurred.

**Remaining input or review.** Every attempted variable lacks an accepted taxon-concept mapping; unreported observations and noncomparable, refused or overlapping chronology still prevent complete ordered event support.

**Cause category.** Native observation and chronology admission refusal rather than missing values imputed as absence.

**Consequence.** The zero-event result retains all requested attempts and cannot be promoted to ecological absence or a four-country event census.

**Precise next acceptance route.** Qualify one exact native variable and accepted concept under a reviewed named chronology, retain null cells and all age refusals, and invoke the public estimator only on complete definitely ordered comparable support.

**Negative or refused result.** All 256 attempts refuse and the public event estimator is invoked zero times. Native default ages are context-only; the alternative includes four refused site 12 claims and remaining interval-order uncertainty.

**Matched denominator.** Site 12: 135 samples, 2580 positive observations, 58 variables; site 3009: 28 samples, 523 positive observations, 70 variables. Two profiles×128 variables=256 attempts; 14 full-coverage attempts represent seven variables twice, not 14 independent events.

- [Retained qualification evidence: docs/report/propagation/source-first-observed/report.json](report.json) (SHA-256 `9d399326f4c9a476df31a062a7f97aeb9f97570dbbf0477449e29d840c75cb45`).

- [Canonical scientific account: reports/science/source-cohorts.md](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/source-cohorts.md).

JSON and CSV retain their domain source and numerical manifests; a reading route does not rerun those producers. PDF exports retain their export inventory and source pins and must be regenerated when their canonical account changes.
<!-- scientific-account-route:end -->
