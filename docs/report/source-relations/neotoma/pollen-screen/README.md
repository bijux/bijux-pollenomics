# Neotoma pollen prerequisite screen

The [summary](summary.json) and [sample decisions](report.json) preserve the
source-bound screen for the corrected relational snapshot. It reads the
authenticated raw Neotoma/EPD capture and the governed relational materialization.
The source snapshot and build IDs are unchanged; the relational manifest is
`6f6777a40b67bd0704eb1a982f19e6d451cad0d6e4a41dfebf5e3f28be33105b`.

The [Ageröds Mosse candidate sample series](agerods-mosse.sample-series.json)
is a source-bound extraction of the first 16 retained samples at Neotoma site
`12` (`neotoma:sample:355236` through `neotoma:sample:355251`). Its 409 native
observations, 32 alternative age claims and exact source row locators reconcile
with the whole-snapshot sample decisions. The first four samples have no
sample-owned comparable age; the following 12 have at least one. All 16 remain
refused for numerical LRA because classification, chronology choice, parameter
binding and historical basin geometry have not been approved. The export retains
360 source-pollen-labelled integer count candidates without inventing a pollen
denominator or selecting among age alternatives. It is a bounded source-series
example, not a four-country LRA result.

The screen requires an agreeing pair of source `pollen` element labels, a finite
integer count and a sample-owned comparable typed age. It finds 10,637 necessary
candidate samples: Denmark 91, Finland 1,797, Norway 3,544, Sweden 5,011 and
unassigned 194. The five partitions sum to 12,388 captured samples, with 1,751
distinct refusals. The complete report retains source row locators and reasoned
sample decisions, including alternatives rather than silently choosing an age.

The screen also reconciles each Swedish-assigned and geographically unassigned
sample's native datum occurrences with its projected sample, dataset, collection
unit and site. Repeated identical native determinations retain their multiplicity;
repeated projected occurrence IDs and reassigned occurrences are refused. The
frozen capture contains 5,764 Swedish-assigned samples and 162,683 projected
occurrences, plus 277 unassigned samples and 9,700 occurrences. Independently
reconciled nonnegative integer `NISP` rows total 158,524 and 233,916,694 in the
Swedish-assigned partition, and 9,348 and 535,691 in the unassigned partition.
These are reported source-unit values across elements, not a terrestrial pollen
denominator or a count of distinct biological grains. Unassigned is not a
Swedish country decision; the screen remains bounded by its frozen input frame.

The chronology projection now follows [Neotoma's rule](https://open.neotomadb.org/manual/chronology-age-related-tables-1.html)
of one default chronology per age type. The previous cross-age-type conflict
classification suppressed valid count observations; the corrected materialization
retains 32 chronology-control payload conflicts and one genuine same-age-type
default conflict. This screen is a prerequisite, not an LRA input or an accepted
taxon/PPE/basin/denominator decision. No LRA or measured-vegetation result is
claimed.

The Swedish and unassigned partitions also reconcile each projected sample age
against the native sample age occurrences, including repeated records and
canonical identifiers. Referenced chronology models are checked against the
native collection-unit roster. A separate model-ownership audit of the frozen
capture found 5,011 Swedish samples with comparable ages and matching retained
models, and 753 without comparable owned ages. The 277 geographically
unassigned samples comprise 194 with matching models and 83 without comparable
owned ages. A missing comparable age does not mean that the sample has no raw
observations. A matching model is a source identity check, not approval of an
age model or admission to LRA. These counts describe the retained capture, not
an exhaustive national site inventory.

## Reproduce

Run the installed `inspect_neotoma_lra_pollen_screen` consumer against
`data/neotoma/raw/neotoma_pollen_dataset_downloads` and
`data/neotoma/relational`. The retained summary binds both exact manifests;
compare those identities and the candidate sample ID digest before reusing a
rerun. The [Nordic direct-pollen result](../../../regions/nordic/direct-pollen/RESULTS.md)
is a separate observed-pollen study with its own age selection and held-out
country procedure.

To regenerate the sample series, call `inspect_neotoma_lra_candidate_series`
from `bijux_pollenomics.analysis.lra.materialization.api` with raw root
`data/neotoma/raw/neotoma_pollen_dataset_downloads`, normalized root
`data/neotoma/relational`, and the 16 explicit sample IDs above. Write
`result.canonical_json` without an added newline. Its SHA-256 is
`77666e63575f5da0a82842d33d72b0527dc7a592691e8560e595b04d5cd69071`.

To replay the source-occurrence and unit-count reconciliation, run the actual
screen and print its separate native audit totals:

```sh
PYTHONPATH=packages/bijux-pollenomics/src:packages/bijux-pollenomics-dev/src \
  .venv/bin/python - <<'PY'
from pathlib import Path
from bijux_pollenomics.analysis.lra.materialization.neotoma.accounting import source_accounting
from bijux_pollenomics.analysis.lra.materialization.neotoma.pollen_screen import assess_neotoma_pollen_screen
from bijux_pollenomics.analysis.lra.materialization.neotoma.swedish_occurrences import swedish_native_occurrences
from bijux_pollenomics.analysis.lra.materialization.reading import read_neotoma_evidence

evidence = read_neotoma_evidence(Path('data/neotoma/raw/neotoma_pollen_dataset_downloads'), Path('data/neotoma/relational'))
assess_neotoma_pollen_screen(evidence)
_, totals, _, _ = swedish_native_occurrences(evidence, source_accounting(evidence, None).indexes['samples'])
for key, value in sorted(totals.items()):
    print(*key, value)
PY
```

To audit the retained Swedish and unassigned sample age models separately,
call `audit_chronology_ownership(evidence)` from
`bijux_pollenomics.analysis.lra.materialization.neotoma.chronology_ownership`
with the source authorities above. An absent retained model stays unresolved;
a matching model does not select a chronology for LRA.

To reproduce the compact summary from the retained complete sample decisions:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=packages/bijux-pollenomics/src:packages/bijux-pollenomics-dev/src \
  .venv/bin/python -m bijux_pollenomics_dev.source_completion.neotoma_screen_summary \
  --repository . \
  --screen docs/report/source-relations/neotoma/pollen-screen/report.json \
  --output artifacts/jobs/neotoma-screen-summary/summary.json
```

Use an absent artifact output and compare its bytes with `summary.json`.
This exporter checks the candidate digest, refusal scope and country totals,
then reconciles every sample identity and country against the validated raw and
relational source authorities. It preserves the parent report values; it does
not establish original acquisition custody or approve a scientific prerequisite.


<!-- scientific-account-route:begin -->
## Scientific verification and limits

Native source hierarchy, chronology, units, taxon/count/parameter correspondence and unresolved physical/historical/review acceptance.

**Supported claim.** The screen preserves source-bound necessary count/typed-age candidates and explicit refusals, including a bounded 16-sample Ageröds series.

**Unsupported claim.** Necessary candidates and source pollen labels are not approved taxon/count/PPE/basin decisions or executable LRA inputs.

**Actual verification performed.** Read the whole-snapshot summary, decision denominators and 16-sample source-series export; no source materialization or screen replay.

**Remaining input or review.** Chronology alternatives, classification, parameter binding, measured support and basin/use authority require qualified decisions.

**Cause category.** Prerequisite screening is deliberately weaker than scientific admission.

**Consequence.** The candidate list must retain refused and unassigned populations and source alternatives.

**Precise next acceptance route.** Qualify the selected physical samples, age model, taxa/counting scheme, parameters and geometry before forming a request.

**Negative or refused result.** 1,751 distinct samples refused; all 16 example samples remain numerically LRA-refused; 0 accepted samples.

**Matched denominator.** 12,388 captured samples→10,637 necessary candidates/1,751 refused; example 16 samples/409 observations/32 alternative ages/360 integer pollen candidates.

- [Retained qualification evidence: docs/report/source-relations/neotoma/pollen-screen/summary.json](summary.json) (SHA-256 `6c6a6c05ee04d5c7d1105fcb78869f70a5302795ef4918932849e6e1ff2ed9fe`).

- [Retained qualification evidence: docs/report/source-relations/neotoma/pollen-screen/agerods-mosse.sample-series.json](agerods-mosse.sample-series.json) (SHA-256 `77666e63575f5da0a82842d33d72b0527dc7a592691e8560e595b04d5cd69071`).

- [Canonical scientific account: reports/science/source-cohorts.md](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/source-cohorts.md).

JSON and CSV retain their domain source and numerical manifests; a reading route does not rerun those producers. PDF exports retain their export inventory and source pins and must be regenerated when their canonical account changes.
<!-- scientific-account-route:end -->
