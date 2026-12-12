# Where the released example and published archive diverge

## Our decision

We compared the author R example, our installed calculation and the pinned
June 2021 PANGAEA 937075 archive only on the exact common 100–350 BP
window. We paired 31 taxon means and 31 standard errors for each of grids
512 and 562: 124 numerical values in all. We converted author fractions to
percentage cover before comparison and kept the 31-taxon mean vectors
unrenormalized. The [124-row ledger](../../../docs/report/publication-replay/landclim-published-window-provenance/paper-correspondence.csv)
and [machine summary](../../../docs/report/publication-replay/landclim-published-window-provenance/report.json)
retain the exact values, archive identity and source hashes.

## What we found

Our installed calculation and independently executed author R agree to at
most `1.238e-11` percentage points on the selected rows. The larger archive
differences occur in the independent R values as well as our implementation.

| Grid | Largest mean gap, percentage points | Largest SE gap, percentage points | Mean L1 gap, percentage points | Total variation | Hellinger |
| --- | ---: | ---: | ---: | ---: | ---: |
| 512 | 9.19787 | 3.21615 | 18.481237 | 0.092406 | 0.078055 |
| 562 | 10.55270 | 4.25814 | 22.140770 | 0.110704 | 0.101288 |

Both 31-taxon mean vectors sum to 100 percent within `1e-6` percentage
points. We calculated L1 as the sum of absolute percentage-point gaps,
total variation as L1 divided by 200, and Hellinger on the nonnegative
mean fractions. The two largest-gap taxa explain 72.9% of grid 512's L1
gap (Cyperaceae and Calluna vulgaris) and 94.0% of grid 562's gap
(Calluna vulgaris and Poaceae). The largest SE discrepancies follow
Cyperaceae and Calluna vulgaris in grids 512 and 562 respectively. The
[generated numerical interpretation](../../../docs/report/publication-replay/landclim-published-window-provenance/REPORT.md)
records medians and further calculation detail.

For the largest mean gaps, grid 512 has 45.897505558566% in the author
example and 36.69963440592% in the archive for Cyperaceae; grid 562 has
13.3884574844132% and 23.9411569257323% respectively for Calluna vulgaris.
The signed author-minus-archive gaps are therefore +9.197871152646 and
−10.5526994413191 percentage points.

## Basin metadata difference

For grid 512 and the 100–350 BP window, the six example sites with
available counts correspond by filename to six rows in the [Fyfe et al. (2021), LandClim II
metadata deposit](https://doi.org/10.1594/PANGAEA.937075). The deposit marks
each as a bog with data in that window; their listed radii agree with the
[pinned example metadata](https://github.com/rmfyfe/landclimII/blob/abe405342e0b107a050271a986d566891526e65c/site.metadata.csv),
which specifies model code 2 (lake). The deposit also lists two additional
bog records for this grid and window. The deposit's metadata is licensed
under CC BY 4.0; its terms do not establish reuse rights for the example
inputs. This mismatch identifies a difference to investigate, not the
basin settings or site membership used in the historical production run,
and does not establish the cause of the numerical gap above.

### Conditional paired basin sensitivity

For the six filename-matched grid 512 sites, we held the retained TW2 count
vectors, radii, taxon order, PPE, fall speeds, wind speed, regional extent and
all 1,000 saved site-index draws fixed. The publication-profile Python
consumer was then evaluated twice, changing only its deposition model from
lake to peatland. The lake results match all 31 retained author-R means and
standard errors at the existing replay tolerances. The input receipt and
metadata ledger were checked before and after the comparison; this is a
paired intervention on the retained example, not another historical replay.

Across the 31 mean-cover values, the sum of absolute lake-to-peatland changes
is 12.154866 percentage points; the largest absolute change is 4.896417
percentage points for Calluna vulgaris. The sum of absolute changes in the
reported standard errors is 3.482801 percentage points. Every retained draw
has at least one changed closed-cover component. The reported mean remains
the source's Qa-ratio mean and the standard errors retain its 999-denominator
calculation. These numbers compare modeled results under two declared basin
assumptions; they neither identify the historical production setting nor
attribute any part of the archive difference to basin type. Matching recorded
window bounds and filenames does not establish identical sample membership.

The [source-bound check](../../../packages/bijux-pollenomics-dev/tests/essd_reproduction/author_basin/test_tw2_intervention.py)
requires separately held author inputs and does not redistribute them. The
metadata source's CC BY 4.0 status does not grant rights to those inputs.

## What this changes

We retain a source-version question rather than diagnosing a Python-only
calculation error. The released 2016 example and the June 2021 archive have
not been authenticated as using identical raw pollen revisions, selected
chronologies, preparation and aggregation. Our
[window alignment](../../../docs/report/publication-replay/landclim-window-alignment/README.md)
identifies TW2 as the sole exact interval match among 25 author/archive
windows; we did not shift other intervals into a false correspondence.

These are distances between two modeled products. They are neither an
independent measured-vegetation score nor full reproduction of the 1,128
published sequences. Our [publication account](../publication-correspondence.md)
retains the source-owner questions on raw rows, interval meaning and the
archive PFT/LCT transformation.

## Reproduce the bounded comparison

With the two upstream governed correspondence ledgers and the private
author-name crosswalk available, run the producer into an absent artifact
directory:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=packages/bijux-pollenomics-dev/src \
  .venv/bin/python -m bijux_pollenomics_dev.essd_reproduction.published_window_provenance \
  --author-csv docs/report/publication-replay/landclim-author-example-correspondence/paper-correspondence.csv \
  --author-report docs/report/publication-replay/landclim-author-example-correspondence/report.json \
  --published-csv docs/report/publication-replay/landclim-published-window-correspondence/paper-correspondence.csv \
  --published-report docs/report/publication-replay/landclim-published-window-correspondence/report.json \
  --crosswalk-csv ../bijux-pollenomics-data/landclim/author-reference/reference/taxon-name-crosswalk.csv \
  --output artifacts/jobs/landclim-published-window-provenance/replay
```

The [governed manifest](../../../docs/report/publication-replay/landclim-published-window-provenance/manifest.json)
records the historical upstream ledgers, private crosswalk, producer and raw
outputs. Current author CSV and JSON differ from those recorded inputs. A
fresh current-input run retains those current identities: its raw Markdown
matches the historical raw Markdown, while its CSV has three tiny changes in
author-R standard errors (at most 5 × 10⁻¹⁶ percentage points) and its JSON
also records changed input identities. The [reader Markdown](../../../docs/report/publication-replay/landclim-published-window-provenance/REPORT.md)
adds a scientific qualification to the raw Markdown and is a distinct file.

In that CSV comparison, the manifest-pinned historical output SHA-256 is
`dfecc6d9a36f4f458e2d09a05f4764cb138e42df39f39e646c528025bdc07eb0`;
the current run's CSV SHA-256 is
`4e94395f4aca4ba7888b7a5ffb6b6e076af3da6e52e5497eb25490843c9e9257`.
Its three changed author-R SE values are:

| Grid and taxon | Historical output (percentage points) | Current output (percentage points) | Current minus historical (percentage points) |
| --- | ---: | ---: | ---: |
| 512 Betula | 0.043679140970969200 | 0.043679140970969100 | −1 × 10⁻¹⁶ |
| 512 Pinus | 0.062823651361932800 | 0.06282365136193300 | +2 × 10⁻¹⁶ |
| 562 Pinus | 0.06535255182928100 | 0.065352551829280500 | −5 × 10⁻¹⁶ |

These are output differences between the recorded runs, not evidence of
which historical input or writer caused them. They are much smaller than
the archive gaps. Without the archive-producing inputs and uncertainty
calculation, the individual contributions of source revisions, preparation,
settings and covariance remain unidentified; we cannot rank them or assign
the remaining discrepancy to any one cause.

The qualified owner exposes both modes. Set `BIJUX_SOURCE_ROOT` to an
authorized source root containing `landclim/author-reference`, then run:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=packages/bijux-pollenomics-dev/src \
  python -B -m bijux_pollenomics_dev.source_completion.essd.published_window_provenance \
  --repository . --source-root "${BIJUX_SOURCE_ROOT:?set the qualified source root}" \
  --source-descriptor configs/ci/qualified-report-sources/landclim-author-snapshot.json \
  --mode current --output artifacts/landclim-current-correspondence
```

For the separate exact-input check, use the same command with `--mode
exact-pinned` and a different absent output directory. Exact mode requires the
recorded input and output identities and refuses
different bytes; `--mode current` uses the present ledgers and records their
identities. Neither mode authenticates the missing historical raw inputs
behind the published archive. Source qualification and redistribution rights
remain separate; the hash checks do not bind every read to one open file.

The optional qualified-source integration check exercises the real numerical
writer with a synthetic manifest pinned to the identified current inputs and
outputs, and tests a changed-window refusal. It does not authenticate historical
production. With the source root set as above and an absent scratch directory:

```sh
BIJUX_LANDCLIM_REPOSITORY="$PWD" BIJUX_LANDCLIM_SOURCE_ROOT="$BIJUX_SOURCE_ROOT" \
  PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=packages/bijux-pollenomics-dev/src:packages/bijux-pollenomics/src \
  python -B -m pytest -p no:cacheprovider --basetemp artifacts/landclim-replay-check \
  packages/bijux-pollenomics-dev/tests/source_completion/essd/test_published_window_real_replay.py
```

Select a different absent `--basetemp` for each run; pytest replaces its
basetemp. Without both configured source and repository paths, these checks
are skipped rather than reported as passed.


<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** Author R/native TW2 pairing is exact numerically within their profile; archive is compared on sole interval match.

**Unsupported claim.** A source-causal diagnosis of the archived difference or retrospective alignment of other windows.

**Actual verification performed.** Retained 124-row TW2 ledger, window alignment and uncertainty-envelope report are cited; index did not rerun.

**Remaining input or review.** Only TW2 is exact interval support; author R and archive means/SEs differ there, but source revisions and producing steps are unknown, so neither mismatched windows nor code failure explain the gap. Resolver: LandClim archive/source producer and qualified chronology reviewer Reopen when: Exact historical TW2 input rows, chronology, transformation and other-window definitions are authenticated and replayed.

**Cause category.** data|comparability|algorithm/numerical

**Consequence.** Report differences as two modeled products; overlapping one-SE envelopes are not a significance test.

**Precise next acceptance route.** Exact historical TW2 input rows, chronology, transformation and other-window definitions are authenticated and replayed. Then update reports/science/publication-correspondence.md.

**Negative or refused result.** Archive mean/SE gaps remain: grid 512 maxima 9.19787/3.21615 and grid 562 10.55270/4.25814 percentage points.

**Matched denominator.** TW2 100–350 BP; 31 means +31 SEs per grid × two grids =124 paired values; 25 windows screened for alignment.

Retained evidence: [docs/report/publication-replay/landclim-published-window-provenance/report.json](../../../docs/report/publication-replay/landclim-published-window-provenance/report.json), [docs/report/publication-replay/landclim-published-window-provenance/paper-correspondence.csv](../../../docs/report/publication-replay/landclim-published-window-provenance/paper-correspondence.csv).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->
