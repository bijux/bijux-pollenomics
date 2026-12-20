# Sämbosjön source age bounds against fixed pollen bins

The [source-bound report](report.json), [111 selected sample rows](samples.csv),
[22-bin coverage ledger](bins.csv) and [boundary ledger](boundaries.csv) compare
the selected Sämbosjön calibrated sample ages with their own reported younger
and older bounds. This is an age-only diagnostic for the existing
[direct observed-pollen result](../README.md). It does not open pollen
observation parts, change the frozen predictions or recalculate scores.

**58 of 111** sample intervals have positive-width overlap with two nominal
500-cal-BP bins; the other **53** lie wholly within their point-age bin. Each
of the **22 scored nominal bins** contains at least one boundary-crossing
sample. All **21 internal boundaries**, 1,000–11,000 cal BP, are crossed by at
least one reported interval. No interval overlaps more than two bins or extends
beyond the existing 1–22 bin range. Nominal bin 1 has three samples and none
has its entire reported interval inside that bin. The bin ledger retains the
point-age sample count, the number of crossing and wholly contained nominal
samples, and the count of intervals that could overlap each bin. These overlap
counts are separate marginal possibilities; they are not a simultaneous
reallocation of the 111 samples.

For an interval `[younger, older]`, a bin counts as overlapped only when their
intersection has positive width. Touching an older bin boundary at one point
does not count as crossing it. The source's point age defines the nominal bin;
the younger and older values define overlap. Every selected point age lies
within its reported bounds. The retained chronology is the source-default
calibrated `Giesecke et al. 2014 (MADCAP)` smooth spline based on IntCal09.
Its sample claims and chronology notes give **no confidence level** for these
bounds, and no joint age posterior was retained. This calculation therefore
does not assign probabilities to neighboring bins or invent new age draws.

The fixed pollen score used point-age bins: 22 bins were scored, with IDW MAE
0.022991 on the declared 16-label subcomposition. Because all 22 bins contain
at least one boundary-crossing sample, their membership is conditional on
the selected point ages. The interval-overlap screen alone cannot tell how a
different age assignment would change each bin's pollen composition, positive
count support or MAE. The [machine report](report.json) binds the selected
sample and chronology identities to the retained Neotoma manifest, age-claim
part, direct-pollen input receipt, prediction freeze and unchanged score files.

## Published age correspondence and fixed-support comparison

The [published EPD age table](https://doi.pangaea.de/10.1594/PANGAEA.804596)
(Giesecke et al., 2013; CC BY 3.0) identifies event `SAMBOTOT` and ID `573`.
The 111 published depths correspond to the retained Neotoma sample depths
after converting metres to centimetres. The point, younger and older numerical ages
all agree within 0.5 year after converting ka to years. The [row-level
comparison](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/publication-correspondence/sambosjon-source-ages/report.json)
records source lines, selected sample and claim identifiers, bin membership,
values and exact differences. The table bytes match the declared source digest;
the acquisition custody has not been authenticated. Depth and numerical
agreement alone do not establish physical-core identity or a rounding rule.

The published table labels the limits as confidence limits; the associated
[paper](https://doi.org/10.1007/s00334-012-0390-y) describes CLAM, 1,000
fitted age-depth relationships and 95% intervals. The selected Neotoma record
instead names `Giesecke et al. 2014 (MADCAP)` and does not state a confidence
level for these claims. Numerical agreement does not establish that its bounds
inherit the published method or confidence level. The inspected [PANGAEA
series metadata page](https://doi.org/10.1594/PANGAEA.804597) inventories
EpdAgeCut, EpdAgeAll, Entity and Control_P; that inventory does not identify
the fitted joint curves. This check examined the series inventory and four dataset metadata pages,
not the contents of all four datasets. No usable source-bound joint law was identified in that search,
and posterior skill remains unassessed. This is not a global absence claim.

The retained [interval-contained sensitivity](../interval-support/README.md)
compares the unchanged predictions on the same 21 supported bins and retains
all [111 sample dispositions](../interval-support/samples.csv), [22 bin
outcomes](../interval-support/coverage.csv) and [66 score or refusal
rows](../interval-support/scores.csv). It retains 53 samples, excludes 58
crossing samples, and refuses bin 1 for all three methods. An earlier recorded
producer and verifier run reproduced its scientific values. A current local
replay on Python 3.11.18 and 3.12.16 refused exact equality on frozen parent
scores due to differing binary64 values; it did not produce a new comparison.
That refusal does not establish its cause or invalidate the earlier receipt.
Neither marginal bounds nor this fixed-support sensitivity provide independent
age draws, probabilistic joint reallocations or measured vegetation accuracy.

The correspondence can be checked against a locally qualified copy of the
published table using `bijux_pollenomics_dev.source_completion.pollen_age_support.sambosjon_published_ages`;
its digest binds bytes, not their acquisition history.

Replay from the repository root into an absent directory under `artifacts/`:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m \
  bijux_pollenomics_dev.source_completion.sambosjon_age_bounds \
  --repository . \
  --output artifacts/jobs/sambosjon-age-bounds/replay
```


<!-- scientific-account-route:begin -->
## Scientific verification and limits

Named Nordic source/development wrapper; its own source denominator remains separate from canonical study/account limits.

**Supported claim.** All 111 selected depths match the named published event and ID after unit conversion, and each age value differs by at most 0.5 year; the retained fixed-prediction comparison covers 21 supported bins.

**Unsupported claim.** The correspondence does not prove physical-core identity, a rounding rule, Neotoma confidence semantics, joint age probabilities or measured vegetation accuracy.

**Actual verification performed.** Compared pinned selected ages against the declared published-table bytes with exact rational arithmetic; the historical retained support verifier accepts its report. Current local strict fixed-score replay refused binary64 differences and did not produce new scores.

**Remaining input or review.** Published CLAM 95% intervals cannot be transferred to the selected MADCAP claims from numerical correspondence alone. The inspected PANGAEA series and four dataset metadata pages do not identify a usable joint law; dataset contents and qualified chronology review remain.

**Cause category.** Marginal chronology correspondence and conditional fixed-support comparison.

**Consequence.** Crossing samples alter the conditional observed-pollen composition; the retained comparison is descriptive and does not propagate a joint age posterior.

**Precise next acceptance route.** Resolve the strict replay discrepancy using an authorized reproducible runtime and obtain a source-qualified joint chronology before any probabilistic skill analysis.

**Negative or refused result.** The current strict replay refused frozen parent-score differences; nominal bin 1 has three refused method rows and receives no zero-error score.

**Matched denominator.** 111 numerically matched selected samples; 53 contained and 58 crossing; 21 of 22 supported bins; 63 scored and three refused fixed-prediction rows.

- [Retained qualification evidence: docs/report/regions/nordic/sambosjon-direct-pollen/age-bounds/report.json](report.json) (SHA-256 `6635c81d545db1114736814e1efcadc8f62c1ce0d6400f1d7f92de685b9a6223`).

- [Retained qualification evidence: reports/science/publication-correspondence/sambosjon-source-ages/report.json](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/publication-correspondence/sambosjon-source-ages/report.json) (SHA-256 `2eb23a963ff0b1f8de4b447a152a9544b60320f08f9249380a844348cbda10cd`).

- [Retained qualification evidence: docs/report/regions/nordic/sambosjon-direct-pollen/interval-support/report.json](../interval-support/report.json) (SHA-256 `89d33e6a2a0f5a352764093972c02e29f4c7d9eef1988fbff3fb3029a71326dc`).

- [Canonical scientific account: reports/science/sambosjon-direct-pollen.md](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/sambosjon-direct-pollen.md).

JSON and CSV retain their domain source and numerical manifests; a reading route does not rerun those producers. PDF exports retain their export inventory and source pins and must be regenerated when their canonical account changes.
<!-- scientific-account-route:end -->
