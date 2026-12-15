# SEAD interval-set review

This review binds the pinned `sead-full-evidence-39bfff6a-ce80714e` capture to
the Nordic chronology export. The claim index has SHA-256
`b9accf421059eebf95b75a8c22fd237f4d51991fbc868e79530d20a694e6cd21`.
The [machine-readable report](report.json) records the six claim-part hashes,
native source-table hashes from the age-basis review, and both GeoJSON hashes.
The [site inventory](sites.csv) lists every exported site, including sites with
no eligible dated record.

All 25,109 claims were checked against native age records. Exactly 13,170
eligible AD calendar-year claims appear once each in 7,244 distinct exported
record-interval features. The remaining 11,939 contextual, unresolved, or
refused claims contribute no record interval. Of 2,069 sites, 370 have at least
one eligible record interval; 299 of those have two or more separated interval
components. Components merge only when their closed integer-BP intervals
overlap or are adjacent. A gap stays a gap.
Native claim bounds, record bounds and counts must be integers; booleans and
fractional values are refused. Missing site-display bounds remain missing.

The source-support reader can also check and return equal-credit totals for
claims with identical bounds. For example, after selecting a trusted compiled
coverage-credit checker, run:

```bash
python -m bijux_pollenomics_dev.source_completion.sead.site_support . 3946 \
  --grouped-credit-checker "$SEAD_CREDIT_CHECKER"
```

Each returned group identifies its source claims and gives its exact combined
fraction. These values allocate represented support years; they are not event
probabilities or dating precision. The checker remains conditional on the
pinned source identities and the selected executable.

Site 3840 (`000ef3d9-389f-46cd-8cf9-a9c49507f5cd`) provides a native-backed
regression: 79 eligible claims form 11 exported record features. Their union is
82–83 and 105–107 BP; 84–104 BP is unobserved. Its site display span is
82–107 BP and must not imply dated evidence in that gap. The fieldwork
time-aware count, human-overlap score, and nearby temporal anchors now refuse
`SEAD` / `sead-sites` display envelopes. The site still counts toward spatial
site density. Record-level SEAD features remain separate in the export.

The numeric site span is a display envelope. It is never an analytic interval
or an event observation. This review verifies interval preservation and
source linkage; it does not approve qualified ages, scientific chronology
selection, first-observed events, or propagation. Fieldwork ranking currently
loads the site layer for SEAD context, so it cannot claim record-level SEAD
temporal support until a governed record-interval join is added.

## Inspect a retained site

With the repository's development package and retained source files available,
run the following from the repository root, replacing `3840` with the exact
SEAD source site identifier:

```sh
python -m bijux_pollenomics_dev.source_completion.sead.site_support . 3840
```

To query an inclusive BP window and verify the represented phases with a
trusted compiled interval checker, run:

```bash
python -m bijux_pollenomics_dev.source_completion.sead.site_support . 3840 \
  --window-bp 84 104 --interval-checker "$SEAD_INTERVALS_CHECKER" \
  --window-checker "$SEAD_WINDOW_CHECKER"
```

For this site and window the reader reports zero supported integer labels. A
window that crosses 83–105 BP returns the two supported endpoint labels and
keeps the gap. The result describes record support only; it does not infer
absence, occupation or a dated event, and it does not enable temporal ranking.
A second trusted `--window-checker` can validate the reported intersection
endpoints against those checked phases. Its theorem covers membership of every
represented integer tick. Source identity, Python encoding and count arithmetic,
and executable custody remain separate assumptions.

The JSON lists disjoint phases and gaps, claim-level equal coverage credits,
individual withdrawals that split a phase, and any conditional one-sided
screens with their source claim IDs. Equal credit is an accounting convention,
not dating precision or event probability. A split is a change to displayed
record support, not evidence of a settlement hiatus. One-sided screens remain
conditional on provider interpretation and cannot admit a bounded date. The
command checks the retained input identities but does not invoke a Lean checker
or establish source authenticity or independent scientific review.

## Reproduce

From the repository root, choose an absent output directory under `artifacts/`:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -c \
  'from pathlib import Path; from bijux_pollenomics.collection.sources.sead.evidence.review.interval_sets import write_sead_interval_set_review; write_sead_interval_set_review(Path("data"), Path("artifacts/jobs/sead-interval-sets/reproduction"))'
```

Compare the generated `report.json` and `sites.csv` byte-for-byte with the
governed files in this directory. The focused review and fieldwork tests passed
18 cases; mypy and Ruff passed for the four affected Python files.


<!-- scientific-account-route:begin -->
## Scientific verification and limits

Source-native/context/propagation evidence: source units and eligibility/refusal populations do not become pollen observations or ecological events.

**Supported claim.** The interval review preserves disjoint eligible record support and unobserved gaps instead of using site envelopes analytically.

**Unsupported claim.** Numeric display spans are not continuous dated occupation, arrival, event or propagation intervals.

**Actual verification performed.** Read interval totals, site inventory and native-backed site 3840 gap witness; no map filter or claim consumer rerun.

**Remaining input or review.** Qualified chronology/event meaning and governed record-level temporal joins for future ranking remain missing.

**Cause category.** Display envelopes overstate temporal support if used as observations.

**Consequence.** Spatial site density may use context points; time-aware analytic support must refuse their display hulls.

**Precise next acceptance route.** Qualify record-age/event meaning and add an explicit source-bound record-interval join before temporal ranking or propagation.

**Negative or refused result.** 11,939 claims contribute no record interval; site 3840 gap 84–104 BP stays unobserved; 0 ecological events admitted.

**Matched denominator.** 25,109 reviewed claims→13,170 eligible claims/7,244 record intervals; 2,069 sites, 370 with intervals/299 with separated components; site 3840 has 79 claims/11 records.

- [Retained qualification evidence: docs/report/source-relations/sead/interval-sets/report.json](report.json) (SHA-256 `b2c7fe1f2e4ab7b1d331031abcc4fac9bd484d81345f463df5d3f08085a0735c`).

- [Retained qualification evidence: docs/report/source-relations/sead/interval-sets/sites.csv](sites.csv) (SHA-256 `75b37bccd76b3e523d976f754ec562d07b0b6ce6059c9676d4ec45cd4cedfacf`).

- [Canonical scientific account: reports/science/source-cohorts.md](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/source-cohorts.md).

JSON and CSV retain their domain source and numerical manifests; a reading route does not rerun those producers. PDF exports retain their export inventory and source pins and must be regenerated when their canonical account changes.
<!-- scientific-account-route:end -->

## Comparing support across sites

The multi-site reader compares the exact retained closed integer BP phases for
explicit SEAD source-site IDs. It reports each site's source UUID and phases,
pairwise intersections, and the common intersection. Missing sites and sites
without eligible support are reported separately and make the common result
unavailable; an empty list means all selected sites have support but no common
label. Input digests and claim ownership are checked by the retained source
reader. A shared supported label describes record support and does not establish
a realized event or simultaneous occupation.

```sh
python -m bijux_pollenomics_dev.source_completion.sead.site_comparison . 3817 4093 4178
```

For these three retained sites the pairwise intersections include 69, 71 and
72 BP respectively, yet the common intersection is empty. The reader is a
finite interval computation. Supplying `--checker PATH` additionally checks
each emitted pairwise and common intersection with the trusted Lean executable;
the default invokes no Lean checker. Neither mode establishes source authenticity
or independent scientific review.
