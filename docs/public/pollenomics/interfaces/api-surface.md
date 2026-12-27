---
title: API Surface
audience: reader
type: reference
status: canonical
owner: bijux-pollenomics-docs
last_reviewed: 2026-10-16
---

# API Surface

Bijux Pollenomics exposes a deliberately small integration surface. The
installed command, the top-level Python facade, and governed files are current
interfaces. The versioned OpenAPI document is a frozen compatibility target;
it does not imply that this repository operates a live HTTP service.

## Supported Interfaces

| Interface | Current role | Appropriate use | Authority |
| --- | --- | --- | --- |
| `bijux-pollenomics` | canonical command | inspection, collection, evidence review, and publication workflows | command help, exit status, and written contract surfaces |
| `pollenomics` | compatibility command | the same workflows under the shorter distribution name | delegates to the canonical runtime |
| `bijux_pollenomics` | Python facade | embedding collection, reporting, and product-scope operations | names exported by the package root and public API modules |
| `bijux_pollenomics.analysis.lra.api` | optional exploratory reconstruction | validate explicit inputs or execute REVEALS/LOVE/paired/series requests | source-bound request and exploratory product manifest |
| governed JSON, CSV, GeoJSON, Markdown, and HTML | persisted exchange and publication | inspection, reuse, review, and downstream analysis | the owning manifest or evidence contract |
| OpenAPI v1 | future HTTP compatibility target | client design and schema review | pinned schema plus `schema.hash` |

```mermaid
flowchart LR
    Intent["integration need"] --> Choice{"required boundary"}
    Choice -->|operator workflow| CLI["canonical command"]
    Choice -->|Python composition| Python["package facade"]
    Choice -->|data reuse or audit| Files["governed files"]
    Choice -->|future HTTP client| OpenAPI["frozen OpenAPI v1"]
    CLI --> State["governed data or publication"]
    Python --> State
    Files --> State
    OpenAPI -. "describes a compatibility target" .-> State
```

## Python Surface

The stable Python facade is the package root:

```python
from bijux_pollenomics import (
    collect_data,
    generate_country_report,
    generate_multi_country_map,
    generate_published_reports,
)
```

The root also exports result types and product, ownership, surface, runtime,
and alias contracts. Specialized integrations may use
`bijux_pollenomics.collection`, `bijux_pollenomics.reporting`, and
`bijux_pollenomics.command_line`; deeper modules remain implementation detail
unless their owning API explicitly exports a name.

The `pollenomics` package re-exports the canonical runtime facade. It is an
identity-compatible entrypoint, not an independent scientific API.

### Root Export Families

| Family | Root exports | Contract |
| --- | --- | --- |
| collection | `collect_data`, `collect_context_data` | write collector-owned source state and return `DataCollectionReport` or `ContextDataReport` |
| publication | `generate_country_report`, `generate_multi_country_map`, `generate_published_reports` | write one owned publication boundary and return its report type |
| product inspection | `build_product_scope`, `build_surface_map`, `build_ownership_map` | return immutable descriptions without changing governed state |
| distribution contracts | `runtime_surface_contract`, `compatibility_alias_contract` | identify the canonical runtime and the short-name delegation boundary |

The facade deliberately does not export a general harmonization, inference, or
HTTP-service object. Absence from this table is therefore material when
evaluating the current product boundary.

### Call And Result Contract

Public workflow functions take explicit filesystem roots and scientific scope
instead of discovering authority from process state. Collection returns a
`DataCollectionReport`; country, multi-country, and complete publication calls
return their corresponding report types. These results summarize the
completed operation. The written bundle and its manifest remain the durable
exchange surface.

Calls that publish a bundle replace their owned output through staging. A
caller must therefore treat the output root as an ownership boundary, not as a
directory for unrelated application files. Invalid empty scopes are rejected
before publication, while source, evidence, and contract failures propagate
as failures rather than returning a plausible partial report.

```python
from pathlib import Path

from bijux_pollenomics import generate_country_report

report = generate_country_report(
    version_dir=Path("data/aadr/v66"),
    country="Sweden",
    output_dir=Path("artifacts/example-country"),
    context_root=Path("data"),
)

print(report.total_unique_samples, report.output_dir)
```

This example writes to `artifacts/` for inspection. Selecting a governed
publication root is a separate decision with review obligations.

## File Interfaces

Files are often the strongest integration boundary because they retain state
that can be inspected without executing the runtime:

- source-family captures and normalized records preserve acquired evidence;
- review and governance records preserve ambiguity, fitness, and exclusion;
- publication manifests preserve membership and product scope;
- GeoJSON and tables carry reusable public rows;
- Markdown and HTML render interpretation without replacing structured
  authority.

Consumers should join records by declared identifiers and consult the owning
manifest before interpreting a copied field. A convenient downstream copy is
not automatically the authority for that fact.

## OpenAPI Status

`apis/bijux-pollenomics/v1/` contains `schema.yaml`, a pinned JSON rendering,
and the governed schema digest. It defines health, published-report discovery,
atlas summary, and Nordic country-summary shapes that future HTTP delivery
must preserve.

The schema is reviewable today, but the repository does not promise that its
server URL is currently deployed. Until an HTTP service is separately
published and operated, use the CLI, Python facade, or checked-in artifacts.

The frozen document currently defines four read shapes: health, published
report discovery, atlas summary, and one Nordic AADR country summary. It is not
a serialization contract for every database record or runtime command. A
future adapter must map those read shapes to governed publication state rather
than treating the schema as an alternate evidence database.

## Compatibility Rules

- command aliases must resolve to the same runtime behavior;
- public Python exports may evolve only through an explicit compatibility
  decision;
- governed file meaning is carried by schemas, manifests, and evidence roles,
  not by filename alone;
- a changed OpenAPI schema requires a matching pinned rendering and digest;
- internal module layout may change without redefining a supported interface.

## Compatibility Posture

Compatibility protects observable meaning, not every implementation detail.
For a supported surface, a compatible change preserves accepted inputs,
result interpretation, evidence roles, artifact identity, and failure
semantics. New optional fields may extend a structured record only when older
consumers can continue to identify the record and its governing contract.

Compatibility must be assessed separately for each affected dimension:

| Dimension | Observable contract |
| --- | --- |
| invocation | callable name, arguments, defaults, accepted values, and exception or exit behavior |
| result | return type, required fields, status meaning, and distinction between success and refusal |
| persisted data | schema, stable identifiers, fact ownership, null and precision semantics, and joins |
| publication | manifest identity, scope, membership, companion artifacts, warnings, and exclusions |
| scientific posture | evidence role, admitted population, claim ceiling, and release language |

A source-compatible function can still introduce an incompatible scientific
change if it silently changes the admitted population or the meaning of a
precision field. Conversely, adding an optional rendering can be compatible
when the manifest, members, roles, and governing facts remain unchanged.

A rename, removal, changed default scope, weakened refusal, or altered
publication membership is not a cosmetic change. It requires an explicit
compatibility decision and a migration path appropriate to the affected CLI,
Python, file, or OpenAPI consumer.

## Optional landscape reconstruction facade

`validate_lra_inputs(payload, input_root=...)` returns an immutable
`ValidatedRequest`. `run_lra_request(payload, input_root=..., destination=...)`
returns an `LRAProduct` containing the new directory and byte/scientific content
hashes. Both require the optional extension when checking numerical settings.
`LRARefusal` carries a stable reason, detail and optional numerical diagnostics.
Importing the host facade does not import the numerical extension.

`read_lra_product(directory, expected_manifest_sha256=...)` reopens a complete
bundle as `VerifiedLRAProduct`, without requiring the numerical extra. The digest
argument is optional; without an independently retained digest the check proves
internal byte consistency, not authorship. Its `love_draw_mean_assessments`
identify each LOVE stage, the check status and the attempted, surviving and
zero-positive-mass draws in each checked ring. For retained analytical draws,
the reader checks per-draw conditioning and mean consistency with a reported
binary64 summation bound for each population; it does not verify other statistics, fit or scientific
approval. Unretained draws, unsupported profiles, missing optional NumPy and
resource limits are explicitly unverified. Set
`require_consistent_love_draw_means=True` to refuse when this mean check cannot
be completed. The default does not change the request's sample-retention policy.
For standalone REVEALS, `regional_parameter_identity` reports whether the
request's parameter frame was checked against the recorded typed input digest.
Set `require_verified_regional_parameters=True` to lazily use the optional
numerical package and require that comparison. A missing witness, incompatible
dtype environment, absent package, or unsupported paired profile is refused
when this check is requested. Matching a typed digest does not authenticate the
source, recompute estimates, or approve parameters.
For a native point-REVEALS request, `native_source_input_root=...` reruns the
maintained source evidence and owner, taxon, point-age and pollen-count checks.
The `native_source_identity` status records whether that separate comparison
ran; it does not establish permission, source acquisition or scientific approval.
The report facade accepts the same option and checks it before and after projection.
`run_lra_cached(payload,
input_root=..., cache_root=...)` returns `CachedLRAProduct` with the product,
lookup key and explicit `cache_hit` flag. Every reuse verifies source evidence,
implementation identity and saved outputs; busy or corrupt entries refuse.

For bounded execution, construct `LRABatchItem(item_id, payload)` values and call
`run_lra_batch(items, input_root=..., cache_root=..., report_root=...,
limits=LRABatchLimits(max_workers=2))`. Each attempt needs a new report directory.
The returned `LRABatchResult` retains input order and separate completed, refused,
failed, not-run and unobserved outcomes. Repeat the same items with the same cache
and a fresh report directory to resume; prior attempt receipts do not authorize
reuse. The callable `cancel_requested` option stops new submissions and drains
bounded active work. It does not impose a deadline on individual calculations.
Set the five numerical thread environment controls listed in the CLI contract to
`1` before spawning. The numerical package owns neither batch scheduling nor
report directories.

The host service owns inputs, decisions and publication. Advanced numerical
callers and reporting clients have separate boundaries. Saved-product reporting
uses `bijux_pollenomics.reporting.lra_products.api.render_lra_report(product_directory,
expected_manifest_sha256=..., geometry_path=..., expected_geometry_sha256=...,
destination=...)`. Both supplied files are content-bound; an existing destination
is refused. This function preserves the original product, native numerical tables
and source lineage without importing or running the optional numerical engine
by default. Its `require_verified_regional_parameters=True` option performs
the same optional typed check before projecting the saved values.
The result is exploratory and records mapped and refused site counts. A map
anchor needs an explicit geometry declaration; a numerical pairing coordinate
does not locate a site. Source-geography and unsupported temporal profiles remain
explicit map refusals with their original data retained in downloads.

Advanced numerical
callers may use `bijux_pollenomics_lra.api`; doing so alone does not create an
admitted host product. The request schema and unsupported assumptions are
described in [LRA engine integration](../architecture/lra-engine.md).

## Held-out prediction primitives

`bijux_pollenomics.analysis.lra_validation` separates frozen prediction from
vegetation and pollen scoring. `predict_spatial_baseline` requires exactly one
admitted closed taxon composition per training-site group and verifies the
complete dependency graph against the held-out fold. Its named methods are
`training_mean`, `nearest_site`, and `inverse_distance_squared`.

Distance methods require an unrounded admitted distance for every training
group. Nearest-site ties are averaged. The fixed inverse-square method uses all
training groups, except that exact zero-distance ties are averaged on their own.
Its weights are scaled before normalization to avoid overflowing at small
distances; distances and method remain part of the input identity. Neither the
exponent nor the neighborhood is selected using held-out outcomes. These are
deterministic baselines without predictive intervals or a fitted spatial model.

`predict_withheld_site` passes the selected vegetation prediction and separately
admitted regional, parameter, geometry and temporal inputs to the numerical
forward callable. It accepts no held-out pollen count or count total. Its frozen
result can subsequently be evaluated with `score_vegetation` and `score_pollen`;
the latter conditions on the now-observed count total. Missing targets and
incompatible taxon denominators remain explicit. These primitives do not
materialize real source observations, choose a regional background, authenticate
scientific review, or constitute a complete experiment runner.

## Supplied joint predictive laws

The advanced owning-module exports in `bijux_pollenomics.analysis.lra_validation.spatial`
include `JointSpatialDraw`, `UnavailableSpatialDraw`,
`propagate_withheld_spatial_draws` and `spatial_identifiability`. They propagate
a supplied paired law through training-only refits and forward calls, retaining
upstream refusal mass. They do not authenticate its physical uncertainty model.
Follow the [runnable supplied-law guide](predictive-uncertainty.md) for the
complete atom, target-group exclusion, omission and failed-mass contracts.

## Governed observation and release-scoring products

The evaluation API exposes a prospective, fixed-order lifecycle rather than a
raw-row scoring shortcut:

1. `build_observation_access_plan` and `start_outcome_access` freeze the exact
   value-free denominator and durably record process-local access start.
2. `read_observation_source_products` reads only the two planned paths and
   returns an `ObservationSourceCompletionReceipt` containing separate
   `MeasuredVegetationSourceProduct` and `HeldoutPollenCountSourceProduct`
   parents, or persists a terminal refusal.
3. `build_authenticated_observation_product` rederives model-free assignments;
   `build_observed_six_cell_product` attaches available outcomes identically to
   each frozen model/baseline pair while retaining source exclusions separately.
4. `evaluate_observed_six_cell_product` accepts only the resulting
   `ObservedSixCellEvaluationProduct` and emits one parent-bound two-protocol
   `ObservedSixCellEvaluationResult`.

Every product has an exact canonical reopen function. Callers cannot substitute
row tuples, source mappings, adapter callbacks or iterables at the release
scorer. Canonical receipts retain structural provenance and process ordering,
but do not prove historical human non-access or authenticate external rights,
taxon decisions, reviewer identity, threshold approval, empirical accuracy or
scientific acceptance.
