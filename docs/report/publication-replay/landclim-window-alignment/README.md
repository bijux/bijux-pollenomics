# LandClim author and archive time windows

The [25-row window ledger](window-correspondence.csv) compares the author
example's BP bounds with the published PANGAEA 937075 filename intervals by
time-window index. **Only TW2, 100–350 BP, matches both bounds exactly.**
Twenty-four shared indices have different time support; TW3 already ends at
750 BP in the author example and 700 BP in the archive. The
[generated report](REPORT.md), [summary](report.json) and [manifest](manifest.json)
retain all intervals, source identities and output hashes.

The separately reported TW2 numerical comparison uses these equal recorded
bounds. Equal bounds do not establish matching endpoint inclusion or sample
membership. The retained generated report predates this qualification and
does not establish those additional properties. This axis check
does not authenticate historical raw-input cohorts or reproduce other windows. Run the producer from the repository root
into a new artifact directory:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=packages/bijux-pollenomics-dev/src \
  .venv/bin/python -m bijux_pollenomics_dev.essd_reproduction.published_window_alignment \
  --bins ../bijux-pollenomics-data/landclim/author-reference/author/bins.csv \
  --lookup ../bijux-pollenomics-data/landclim/author-reference/author/TWlookup.csv \
  --author-report docs/report/publication-replay/landclim-method-profile/reference/report.json \
  --published-report docs/report/publication-replay/landclim-published-window-correspondence/report.json \
  --output artifacts/landclim-window-alignment/replay
```

The producer writes LF line endings. A source-bound replay matches all three
governed outputs byte for byte.


<!-- scientific-account-route:begin -->
## Scientific verification and limits

Published-product versus released-author-example correspondence, not authenticated original input reconstruction.

**Supported claim.** All 25 author time intervals are compared by shared TW index with documented archive filename bounds; only TW 2 (100–350 BP) matches both endpoints exactly.

**Unsupported claim.** Equal bounds do not establish matching endpoint inclusion, sample membership, selected chronology, archived values, historical reconstruction or measured vegetation accuracy.

**Actual verification performed.** The narrative and 25-row ledger/source report were inspected. The retained source-bound replay reproduces its three products with LF CSV. This qualification repeats no axis consumer, archive payload reconstruction, model or R execution.

**Remaining input or review.** Original selected chronologies and historical raw cohorts remain unauthenticated. Other 24 intervals need a separately declared common-support strategy and source data; endpoint relabeling or subtracting 50 years cannot recover those observations.

**Cause category.** data | comparability | assumption

**Consequence.** Compare numerical results under the recorded TW2 labels and equal bounds; do not infer identical endpoint inclusion or sample membership. The 25 axis comparisons do not establish cover/SE agreement or historical data identity.

**Precise next acceptance route.** Authenticate historical chronology, endpoint inclusion and sample selection before claiming common temporal support; define a justified rebinning consumer for the other intervals.

**Negative or refused result.** Twenty-four of 25 intervals differ: TW 1 starts at −65 versus 0 BP, TW 3 ends 750 versus 700 BP, later author endpoints are 50 years older. These remain nonmatches; no window or age is silently relabeled.

**Matched denominator.** 25 interval pairs and 50 endpoint comparisons; only TW2 has equal recorded bounds. The separate two-grid, 31-taxon comparison contains 124 TW2-labeled values; common endpoint inclusion and sample membership are not established.

- [Retained qualification evidence: docs/report/publication-replay/landclim-window-alignment/report.json](report.json) (SHA-256 `5b2892b1972934e484d2530078e9b7c844b6ebc0bcd1aeb08d167d8b7f7bd8f6`).

- [Retained qualification evidence: docs/report/publication-replay/landclim-window-alignment/window-correspondence.csv](window-correspondence.csv) (SHA-256 `3dbfc4914257a0862410a7c3b451a578f2c30b57991c9b0a59bef1b973f9a598`).

- [Canonical scientific account: reports/science/publication-correspondence.md](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/publication-correspondence.md).

JSON and CSV retain their domain source and numerical manifests; a reading route does not rerun those producers. PDF exports retain their export inventory and source pins and must be regenerated when their canonical account changes.
<!-- scientific-account-route:end -->
