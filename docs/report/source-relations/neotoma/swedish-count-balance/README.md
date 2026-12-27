# Swedish sample and observation count balance

This source-custody account retains every sample in the identified Swedish
Neotoma register before deciding whether a measurement is an integer count,
pollen-labelled, or inside the retained chronological screen. The private
ledger records original sample, dataset, collection-unit and observation keys,
source units, specimen labels, exact captured numeric tokens and actual reader
refusals only for sources with effective count-use authority. Blocked sources
retain identity rows with unknown numeric fields. Neither permission nor integer
eligibility approves an investigator's terrestrial pollen denominator.

## Source frame and exclusions

The frozen register contains 5,926 samples in 106 datasets: 5,764 samples at
98 Swedish-assigned sites and 162 samples at three geographically unresolved
sites. Source membership is not a country decision. All samples remain in
`sample-count-balance.parquet`, including empty and screened-out samples.
`observation-ledger.parquet` contains their 170,036 source observation
occurrences. Multiple archive representations and repeated determinations are
not thereby independent biological observations.

Current-public correspondence alone permits 102 datasets, 5,712 samples and
165,254 numeric observation occurrences. Four current-empty public responses
(dataset IDs 53969, 53970, 54004 and 54005) leave 214 samples and 4,782
observation identity rows blocked. In that witness their numeric values, units, specimen labels,
payloads and derived sums are not materialized; unknown counts are null rather
than zero. The permitted numeric partition is 127,438 native pollen-labelled
integer candidates, 295 digitized candidates, 34,301 non-pollen or
unresolved-element count candidates, and 3,220 reader refusals. These categories
plus the 4,782 blocked metadata rows reconcile the complete 170,036-row frame.
Observed counts do not require a chronology, radius, PPE or model-admission
decision. Retained screen status is historical metadata; this producer does
not rerun that screen to authorize or select observed counts.

Normalized specimen review labels remain descriptive metadata. Native pollen
partitions and pollen-only sums require both literal source labels to equal
`pollen`; mixed case or padded review labels cannot acquire native admission
through normalization.

A separately reviewed historical route binds both dated DataCite DOI records
for each of those four native dataset IDs. The records identify version 1.0,
CC BY 4.0 and the native landing pages before the declared 2026 source snapshot.
With those exact records supplied, all 106 retained datasets, 5,926 samples and
170,036 observations pass the count-purpose source-use boundary. Both the
102-source witness and the full-frame replay are retained independently.
Historical licence coverage does not establish a current API download, original
HTTP authenticity or a version field missing from the retained payload. An
applicable reviewer refusal prevents historical fallback.

### Current correspondence and historical authority

The private qualification retains the exact current correspondence status and
groups it by meaning: unavailable capture or download, a mismatched capture
identity, a different native dataset or site/collection owner, changed observations, unresolved
database or DOI identity, malformed source evidence, and a denied or unverified
use decision. An unrecognized refusal is withheld. A current capture difference
or absence does not by itself revoke a separately assessed historical licence;
the retained source must still match the specific reviewed DOI records, date,
purpose, native dataset and source-use conditions. A reviewer or condition
refusal is not overridden by a historical licence alone.

For a historical result the qualification records its retained snapshot and
part digest, site/collection/dataset owner IDs, current response digest when
available, capture digest and the dated licence evidence. These are source and
authority bindings, not proof of original HTTP acquisition or corroboration by
the current response. Any named reviewer decision still requires its own
verified authority and exact source/use scope. Controlled tests exercise these
paths with synthetic reviewer records; they do not assert a real human approval.

### Licensed complete-frame regression reconciliation

The full source-use-qualified replay reconciles the Swedish-assigned partition
of 162,683 observations to 159,337
integer count candidates and 3,346 refusals. Of those candidates, 125,067 have
agreeing pollen specimen labels: 108,167 belong to the 5,011 preliminary
screen candidates and 16,900 remain outside that screen. The passing partition
contains 107,872 native `NISP` rows and 295 `NISP digitized` rows. These are
observation rows, not numbers of grains, admitted LRA samples or recovered
original counts. Other source units, including volume, concentration and
influx, remain separate and never become count totals through unit conversion.

In the complete-frame replay, the exclusive categories are 130,380 native
pollen-labelled integer candidates, 295 digitized candidates, 35,855
non-pollen or unresolved-element count candidates, and 3,506 actual-reader
refusals. These sum to 170,036. The retained screen marks 5,090 register
samples as necessary candidates and 836 as refused; this historical status
is recorded separately from a current source-reader replay.

## Fractional values and original sums

The complete-frame replay checks 204 fractional pollen `NISP` rows on
171 screened samples, in datasets 53966, 54003, 54004 and 54005. Their exact
decimal spellings and rational residues remain attached to the native source
locators. The current-public-only witness has 97 affected samples; the
separately licensed historical sources restore the full 171-sample frame.
Omitting or failing that historical authority leaves the affected numeric
fields blocked rather than forcing the frozen regression totals.
Fractions are not rounded into the integer panel. Source-value totals,
integer-candidate totals and excluded fractional source values are reported
per exact unit and sample. Their difference quantifies reported source values;
it does not estimate a number of true grains. Split grains, replicate averages
and digitisation remain hypotheses unless a source protocol establishes them.

The dataset constraints retain the literal source notes and their hashes.
The reviewed notes for datasets 44727 and 44763 state that adjusted diagram
percentages were back-calculated using an assumed total of 200; the actual
original sums were not reported. The notes for 44897 and 44898 instead refer
to sums shown on the original diagrams. All four describe a tree sum that
excludes Corylus. That source statement is not a general terrestrial pollen
definition and is not transferred to another dataset or revised note.

Original percentage columns, diagram precision and primary/supplementary
traverse protocols are not supplied by these observation records. The ledger
therefore preserves specific unavailable or unresolved states in
`denominator-constraints.csv`. It admits no original terrestrial denominator,
unique count reconstruction, or pooling of supplementary scans. Digitized
units never enter a native-unit sum. Repeated variable/unit groups are exposed
and acquire no independence or duplicate-removal decision from their presence.

The maintained controls test an explicitly declared rounding rule with several
feasible denominators, shared versus distinct scan denominators, and an
unavailable protocol. Candidate percentage constraints require supplied original
values and their documented precision; no original percentage check is claimed
where those inputs are absent. A source-labelled non-pollen addition cannot
change the pollen candidate sum. A separate explicitly synthetic counting
protocol declares terrestrial component identities and an exotic Lycopodium
marker identity. Its exact terrestrial percentages stay at 40% and 60% after
adding 1,000 marker counts; aquatic, spore and unidentified fractions remain
separately visible. This control is not assigned to any real dataset or original
investigator's sum. Equal-size measurements swapped across native
sample owners fail reconciliation even when their overall numeric total stays
unchanged.

## Private products and reproduction

The private bundle contains `sample-count-balance.parquet`,
`observation-ledger.parquet`, `denominator-constraints.csv`, `exclusions.svg`
and `manifest.json`. Stable Parquet columns preserve source fields as JSON
where their native type may vary; nulls do not change the physical schema.
The manifest binds source inventories, register and screen bytes, repository
revision, command, units, support counts, worked included/refused/fractional
measurements and peer hashes. Repository HEAD is not an attestation of the
executing installed code or a clean checkout. Byte verification and legacy
owner reconciliation do not authenticate original HTTP acquisition.

Count analysis, internal use, derivative accounting and private internal export
require four separately recorded per-source publisher grants under the reviewed
CC BY 4.0 policy. The manifest retains those authorities, exact source revisions,
capture pins and attribution conditions; applicable reviewer refusals take
precedence. Public availability alone does not establish correspondence to a
retained source. The four current downloads remain unavailable despite their
separately qualified historical licences. No coordinate,
public-release or scientific-admission permission follows from this product.
The producer writes only a new directory under ignored repository `artifacts/`,
mode 0700, with mode 0600 peers, and refuses replacement or output outside that
boundary. Attribution, literal method notes and sample depth/thickness/support
fields pass a separate metadata analysis/internal/derivative/export boundary.
Their current fields must match the retained source, or the source must have the
reviewed historical licence basis. Original notes and DOI attribution are retained
in the constraints; sample support preserves absent versus explicitly null
fields. No default depth unit, chronology or coordinate is inferred. A metadata
refusal does not suppress independently permitted observed counts. Whitelisted
source text is not anonymised or approved for public release.

Set `NEOTOMA_RAW`, `NEOTOMA_RELATIONAL`, `SWEDISH_REGISTER` and `REGISTER_SHA`
to the separately retained, identified inputs. Also provide the reviewed policy,
independently pinned capture receipt and per-ID current response directory as
`NEOTOMA_POLICY`, `PUBLIC_CAPTURE`, `CAPTURE_SHA` and `PUBLIC_RESPONSES`.
For the reviewed historical route, `HISTORICAL_DOI_RECORDS` names the directory
containing both pinned `datacite-<native-dataset-id>-<0|1>.json` files for each
of the four datasets. This optional route is a bounded reviewed edition, not an
automatic licence inference for arbitrary missing downloads.
From a locked source-register
environment at the repository root:

```sh
mkdir -p artifacts/swedish-counts
uv run --frozen --package bijux-pollenomics-dev --extra source-register python -m bijux_pollenomics_dev.source_completion.pollen_count_balance.products \
  --repository . \
  --raw-root "$NEOTOMA_RAW" --normalized-root "$NEOTOMA_RELATIONAL" \
  --register "$SWEDISH_REGISTER" --register-sha256 "$REGISTER_SHA" \
  --retained-screen docs/report/source-relations/neotoma/pollen-screen/report.json \
  --policy "$NEOTOMA_POLICY" --capture-receipt "$PUBLIC_CAPTURE" \
  --trusted-capture-sha256 "$CAPTURE_SHA" --public-responses "$PUBLIC_RESPONSES" \
  --historical-records "$HISTORICAL_DOI_RECORDS" \
  --output artifacts/swedish-counts/count-balance
```

The frozen relational manifest is
`6f6777a40b67bd0704eb1a982f19e6d451cad0d6e4a41dfebf5e3f28be33105b`;
the raw manifest is
`248dc5c1a8aedc441484f2c0a5d4bc54317329aa4fb96f4a3a16f8cec80c947d`.
The first-register Parquet serialization is
`bd5a94a57196551f9b9cace8c865e2af25e85ec6f8ba97b4bd8b661c7cbfd296`.
Later source editions must report their own reconciled totals. See the
[register account](../swedish-source-register/README.md),
[source prerequisite screen](../pollen-screen/README.md) and
[author parameter boundary](../author-parameter-binding/README.md) for the
distinct source, chronology and parameter qualifications.
