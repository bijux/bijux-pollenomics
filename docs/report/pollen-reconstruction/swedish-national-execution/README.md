# Swedish registered-source execution and completeness

This route produces a private, source-qualified native-depth profile for every
site in one frozen registered frame. It reconciles independently extracted
native owners with the register before planning work, then records supported,
unavailable, refused and incomplete outcomes separately. It does not turn a
completed engineering run into a national vegetation reconstruction.

The assessed frame contains 101 source sites, 104 collection units, 106 datasets
and 5,926 samples: 98 sites are assigned Sweden and three retain unassigned
country status. These are native database owners, not 101 independently verified
physical cores. No registered site is excluded. The scope is the retained
106-dataset register; the broader country-query frame is not silently added.

## Requests and retained results

The fixed request envelope contains 101 sites by 25 declared windows and three
stages, or 7,575 explicit applicability decisions. Source chronology alternatives
also generate separate observed, regional and local requests for open vegetation
and cereals. A missing reviewed classification, denominator, chronology, pooled
input or model recipe produces an unavailable scientific request, not a measured
zero or a numerical failure. Residual requests are not defined without an
approved partition and denominator.

The retained native run produced 101 private source-depth profiles and their
observation and sample-support tables. Its 163 dataset-owned chronology-header
occurrences comprise 145 reported integer identities and 18 explicit null
identities. The latter retain source occurrence identity and raw payloads;
they are not assigned invented native model IDs. The resulting 24,450 conditional
component requests, 7,575 envelope decisions and 101 depth requests reconcile to
32,126 requested records. No regional or local model was fitted. Source age
bounds and claims remain in the private source-chronology attachment without
implying selected ages, common calendar durations or physical independence.

The earlier source-screen check's 89 eligible dataset/unit/model contexts are
not 89 sites or approved models. Its 89 by 25 provisional accounting is distinct
from the full 101-site envelope and the multiple-header request population.
Native-depth evidence proceeds while chronology, terrestrial denominator and
open-vegetation/cereal definitions remain unresolved.

| Private artifact | Meaning and units |
| --- | --- |
| `work-plan.parquet` | One typed record per request, with source-owner digest, edition, site, chronology occurrence, window, panel, method and scenario; eligibility, execution and publication are independent fields. |
| `completeness.json` | Exact expected/planned/returned/rendered multiplicities and stage/component balances; successful accounting is not scientific admission. |
| `rerun-manifest.json` | Source and effective-use identities, producer dependencies, explicit shard receipts including empty shards, and externally pinned per-site checkpoints. |
| `runtime-comparison.csv` | Measured wall seconds for source preparation, batch execution, fresh-process single-site checks and ordering checks; it is not a fitted-model cost forecast. |
| `index.html` and site peers | Private links to source-depth figures, observation tables and unavailable panels; native units, explicit zeros and unreported values remain distinct. |

The retained clean run used two workers and four declared shards. Eight
stratified fresh-process single-site checks and a reversed-order worker check
matched the batch products. A persisted interrupted run exited incomplete;
a new transaction reassessed source use, reused four verified checkpoints and
completed all sites. The 101 site identities, 505 site data peers and request
audit matched the clean run exactly. Timings and receipt metadata need not be
byte-identical. Scale, duplicate, omission, empty-shard, same-total owner-swap,
rights-revocation and indirect-dependency controls are controlled engineering
fixtures, not additional field observations.

## Boundaries and invalidation

Source use is assessed afresh before computation and before any saved product is
read for reuse. Counts, selected source metadata and chronology retain their own
purpose-specific decisions and attribution conditions. This private derivative
route does not grant coordinates or public release. The command below supplies
no reviewer decisions; use it only when no applicable reviewer decisions exist.
Where they exist, call the maintained `build_run` boundary with the authenticated
records and verifier. A matching source hash or earlier permission never replaces
a current decision.

Checkpoint reuse requires matching native owners, source values, effective
rights, configuration and the executed producer/helper inventory. The reader
reconstructs all request axes and outcomes, verifies every shard and peer,
and recomputes the request balances. An untrusted or stale receipt is not a cache
hit. Controlled dependency checks propagate a changed regional donor to local
receivers and keep a KK10-only change separate from pollen-only products.
No fitted regional donor or qualified KK10 comparison was supplied in this
native run, so those controls do not claim a real fitted-model perturbation.

No training panel or national distance statistic is advertised. In particular,
the older fixed two-site physical pilot is not generalized to a national rule.
Non-Point geometry is not converted to an automatic centroid; a model request
needs an independently justified and authorized representative-point/footprint
and radius policy. This does not gate permitted native-depth observations.

Only one frozen register edition was assessed. A second distinct authorized
edition was unavailable, so no empirical edition-to-edition delta is claimed.
The reported additional site/dataset lead and DOI remain outside the frozen
scope until source ownership, capture, rights and scientific use are established.
Controlled source-edition, owner-swap and stale-retry tests do not admit that lead.

## Private reproduction and readback

Use the locked developer package with its `source-register` extra and an absent
output below `artifacts/`. Set each variable to its independently verified retained
input. The raw and normalized files and capture receipt are consumed unchanged.

```sh
uv run --package bijux-pollenomics-dev --extra source-register python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.run \
  --repository . --output artifacts/swedish-national-execution \
  --raw-root "$RAW_ROOT" --normalized-root "$NORMALIZED_ROOT" \
  --register "$REGISTER" --register-sha256 "$REGISTER_SHA256" \
  --retained-screen "$SCREEN" --policy "$NEOTOMA_POLICY" \
  --capture-receipt "$PUBLIC_CAPTURE" --trusted-capture-sha256 "$PUBLIC_CAPTURE_SHA256" \
  --public-responses "$PUBLIC_RESPONSES" --historical-records "$HISTORICAL_RECORDS" \
  --max-workers 2 --shard-count 4
```

The command returns the issued manifest digest. Record it through the trusted
run receipt, then verify the closed private namespace before reading results:

```sh
uv run --package bijux-pollenomics-dev --extra source-register python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.release_products \
  --output artifacts/swedish-national-execution \
  --trusted-manifest-sha256 "$ISSUED_MANIFEST_SHA256"
```

For a controlled interruption, add `--stop-after 3` and use a separate absent
output. Exit 130 records incomplete work. Resume into another absent output with
`--resume-manifest "$PREVIOUS_RERUN_MANIFEST"` and
`--trusted-resume-sha256 "$ISSUED_RERUN_SHA256"`; obtain that digest from the
previous verified manifest, not from an untrusted cache discovery. Source use is
reassessed even when all saved products appear reusable. `--skip-parity` omits
fresh single-process comparisons and records that omission; it is not equivalent
to the default verification run.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** Every declared native source site is accounted for, with private native-depth products and explicit unavailable scientific requests in one frozen 106-dataset frame.

**Unsupported claim.** Engineering completeness does not establish national reconstructed cover, reviewed open-land or cereal fractions, a selected chronology, independent physical cores, measured model accuracy or public-release permission.

**Actual verification performed.** The native/register owner reconciliation, full-frame clean run, fresh-process and reordered execution, persisted interruption/resume and authenticated release readback were exercised. Controlled scale and dependency tests are separate from the native replay.

**Remaining input or review.** Reviewed taxonomy and terrestrial denominator, selected same-source chronology and pooling, qualified regional/local recipes and geometry/radius policy are not supplied. Resolver: source, chronology and model reviewers. Reopen when: those specific inputs are qualified for a declared scientific request; a second authorized edition is required before claiming an empirical edition delta.

**Cause category.** data|model assumptions|comparability|qualified review

**Consequence.** Scientific requests remain unavailable without suppressing permitted source-depth evidence; zero fitted models and unknown quantities remain visible.

**Precise next acceptance route.** Supply authenticated decisions and the missing same-owner scientific inputs, declare methods and scenarios before execution, then rerun the independent request audit and supported numerical engine with fresh source-use assessment.

**Negative or refused result.** No regional or local fit was attempted, residual is undefined, no national training-distance rule is asserted, and no second source edition or additional candidate was admitted.

**Matched denominator.** 101 source sites, 104 collection units, 106 datasets and 5,926 samples; 98 Sweden-assigned sites and three unassigned sites remain separate. The 25-window envelope is a request frame, not an observed duration or a denominator for vegetation cover.

Retained evidence: [execution owner](https://github.com/bijux/bijux-pollenomics/blob/main/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/national_execution/run.py), [request conservation](https://github.com/bijux/bijux-pollenomics/blob/main/packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/completeness/audit.py), [native-depth source account](../swedish-observed-site-profiles/README.md), [source-use account](../../source-relations/neotoma/swedish-source-use/README.md).
<!-- scientific-verification-and-limits:end -->
