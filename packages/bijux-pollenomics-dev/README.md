# bijux-pollenomics-dev

Maintainer-only package for repository-health checks, documentation integrity,
API freezes, and release support in the `bijux-pollenomics` repository.

It is not the owner of runtime commands, source collection, animal aDNA
intake, sample extraction, chronology normalization, coordinate provenance,
scientific review, ranking policy, or publication membership. Those decisions
remain with the canonical runtime and governed evidence boundaries.

<!-- bijux-pollenomics-badges:generated:start -->
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](https://github.com/bijux/bijux-pollenomics)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-0F766E)](https://github.com/bijux/bijux-pollenomics/blob/main/LICENSE)
[![Verify](https://github.com/bijux/bijux-pollenomics/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/bijux/bijux-pollenomics/actions/workflows/verify.yml?query=branch%3Amain)
[![Release PyPI](https://img.shields.io/badge/release-pypi%20workflow-2563EB?logo=githubactions&logoColor=white)](https://github.com/bijux/bijux-pollenomics/actions/workflows/release-pypi.yml)
[![Release GHCR](https://img.shields.io/badge/release-ghcr%20workflow-2563EB?logo=githubactions&logoColor=white)](https://github.com/bijux/bijux-pollenomics/actions/workflows/release-ghcr.yml)
[![Release GitHub](https://img.shields.io/badge/release-github%20workflow-2563EB?logo=githubactions&logoColor=white)](https://github.com/bijux/bijux-pollenomics/actions/workflows/release-github.yml)
[![Docs](https://github.com/bijux/bijux-pollenomics/actions/workflows/deploy-docs.yml/badge.svg)](https://github.com/bijux/bijux-pollenomics/actions/workflows/deploy-docs.yml)
<!-- bijux-pollenomics-badges:generated:end -->

## Package Boundary

Use this package when the question is whether a named repository contract
agrees at a specific revision. Regular runtime users do not need it.

| It may | It must not |
| --- | --- |
| compare declared and observed repository state | choose a locality, chronology, taxonomy, or sample identity |
| validate documentation structure and generated presentation | create scientific truth to make a page pass |
| detect API, dependency, package, or release drift | redefine the public API or package ownership |
| materialize narrowly owned badge or legal-file blocks | rewrite unrelated evidence or report trees |
| refuse unsupported repository or release claims | strengthen missing evidence or erase a blocker |

Its outputs are bounded findings, not scientific observations. Passing one
check establishes only the contract, inputs, execution scope, and revision
that check actually evaluated.

## Maintainer Modules

| Module | Mode | Owned result |
| --- | --- | --- |
| `bijux_pollenomics_dev.api.freeze_contracts` | check | schema YAML, canonical JSON, and digest agreement |
| `bijux_pollenomics_dev.api.openapi_drift` | check | breaking API-field findings against the selected baseline |
| `bijux_pollenomics_dev.docs.badge_sync` | check or sync | generated README badge blocks from package metadata |
| `bijux_pollenomics_dev.quality.deptry_scan` | check wrapper | package dependency findings under repository configuration |
| `bijux_pollenomics_dev.release.license_assets` | check or sync | package legal-file copies from root authorities |
| `bijux_pollenomics_dev.release.version_resolver` | inspect | package version resolved from metadata, Hatch, or tags |
| `bijux_pollenomics_dev.release.publication_guard` | check | prerelease, local-version, and built-artifact findings |
| `bijux_pollenomics_dev.lra_validation.retained_reference` | compare | current installed Python correspondence with the authenticated 43-core/23-domain R reference |
| [Swedish receiver geometry](#swedish-receiver-geometry) | private inventory | authenticated workbook alternatives and pre-fit applicability |

Check modes do not rewrite governed files. Sync modes have narrow write sets:
badge sync owns only marked badge blocks; license sync owns only package legal
copies. Source catalogs, scientific evidence, runtime schemas, and generated
reports remain outside those writers' authority.

## Finding Contract

```mermaid
flowchart LR
    Input["named governed input"] --> Check["maintainer check and invariant"]
    Check --> Outcome{"result class"}
    Outcome -->|satisfied| Evidence["bounded verification evidence"]
    Outcome -->|violation| Owner["authoritative product or repository owner"]
    Outcome -->|unavailable| Rerun["explicit environment or input condition"]
    Owner --> Correction["durable correction"]
    Correction --> Check
```

Keep these outcomes distinct:

| Outcome | Meaning | Correct response |
| --- | --- | --- |
| contract satisfied | observed state agrees for the named inputs | retain focused verification; do not generalize |
| contract violation | evaluation completed and found disagreement | route expected and observed state to the owner |
| invalid invocation | arguments or paths do not satisfy the command contract | correct invocation without claiming repository status |
| unavailable environment | a prerequisite prevented evaluation | record the exact condition required to rerun |
| publication refusal | evidence was evaluated and does not support the requested claim | preserve the refusal until its evidence owner changes |

A finding should name its governed input, invariant, observed state, expected
state, affected identities, revision, and non-destructive next inspection.

### Route A Finding To One Owner

```mermaid
flowchart TD
    Finding["maintainer finding"] --> Relation{"which declared relation disagrees?"}
    Relation --> Authority["authority is wrong"]
    Relation --> Producer["producer mis-materialized state"]
    Relation --> Descendant["descendant is stale or edited"]
    Relation --> Environment["contract could not be evaluated"]
    Authority --> CorrectAuthority["correct the owning contract"]
    Producer --> CorrectProducer["correct producer behavior"]
    Descendant --> Regenerate["regenerate through the owner"]
    Environment --> Blocked["report the exact rerun condition"]
    CorrectAuthority --> Recheck["rerun the independent check"]
    CorrectProducer --> Recheck
    Regenerate --> Recheck
```

One failure may affect many files, but it still has one earliest incorrect
boundary. The maintainer package reports that boundary; it does not gain
permission to rewrite every observed descendant.

## Generated State

When a finding concerns a report, checksum, badge block, legal copy, or frozen
API representation, correct its authoritative input or producer and regenerate
the owned surface. Hand-editing the descendant leaves the next run guaranteed
to restore the disagreement.

Review generated output with:

- producer and exact command;
- input identities and repository revision;
- complete write set;
- added, removed, retained, merged, or split identities;
- semantic and population changes;
- unexpectedly unchanged dependents; and
- focused verification, warnings, and omitted broader lanes.

Successful execution and aggregate counts are summaries, not substitutes for
that evidence.

## Direct Module Checks

From the repository root:

```bash
python -m bijux_pollenomics_dev.api.freeze_contracts --repo-root .
python -m bijux_pollenomics_dev.api.openapi_drift --repo-root .
python -m bijux_pollenomics_dev.docs.badge_sync check
python -m bijux_pollenomics_dev.release.license_assets check
```

Repository Make targets compose these modules into broader maintainer lanes.
Run the narrowest owner-specific check first and retain outputs under
`artifacts/` when terminal status alone is not enough to reconstruct the
verification boundary.

## Retained R Correspondence

`bijux_pollenomics_dev.lra_validation.retained_reference` compares the current
installed Python engine with an explicitly supplied, authenticated R reference
bundle. Its maintained profile pins all 143 original members, including the
certificate, source identity, R runtime, 43 core cases and 23 domain cases.
The historical canonical replay remains a separate reference.

Use a normal noneditable development installation for the selected clean
repository revision. Supply the retained bundle directory and an absent
output directory under that repository's `artifacts/`:

```bash
python -I -B -m bijux_pollenomics_dev.lra_validation.retained_reference \
  --repository . \
  --bundle path/to/authenticated-reference \
  --output artifacts/retained-r-correspondence
```

The interpreter must belong to the selected installation. The consumer checks
installed code and numerical resource bytes against the repository, authenticates
shared fixture inputs, and retains source differences from the original R
execution. A successful report establishes correspondence for those 66 cases.
It records the original R execution separately from the current Python run;
it does not execute fresh R, approve scientific inputs, or certify a release.

## Swedish Receiver Geometry

Use the `source-register` extra and supply the authorized object archive that
contains the registered Swedish observed lake panel source manifest and
protocol. Run from the repository root with an absent destination under
`artifacts/`:

```bash
python -B -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.receiver_history \
  --repository . \
  --receiver-archive "$receiver_archive" \
  --output artifacts/swedish-receiver-geometry
```

The private manifest records source digests, profile identities, and eligible
and excluded association counts. `basin-history.parquet` preserves the workbook
associations. `radius-timeline.svg` marks the alternatives whose time validity
is unavailable. The input protocol can be read independently of fitted LOVE
or REVEALS results. Keep the peers within the source-use boundary.

Supply the same optional `--receiver-archive` to `national_execution.run` to
record receiver preflight dispositions alongside its private work plan. For
independent readback of a release that carries source-linked receiver
evidence, pass `--repository` and the authorized `--receiver-archive` to
`national_execution.release_products` with the trusted manifest digest. A
protected fit needs verified physical ownership and a qualified geometry whose
validity covers the entire sample-age support. Recorded static radii and
reported chronology extents leave that requirement unresolved.

## Documentation Boundary

| Surface | Owned content |
| --- | --- |
| `docs/public/` | product behavior, evidence meaning, workflows, interfaces, limitations, and traceability |
| `docs/internal/` | repository checks, generators, release mechanics, and maintenance ownership |
| `docs/report/` | governed publication, review, qualification, and refusal products |

Documentation checks may detect audience leakage or broken presentation. The
correction still belongs in the owning page, contract, input, or generator; a
maintainer helper does not become a parallel source of scientific meaning.

## Read Next

- [Maintainer package handbook](../../docs/internal/pollenomics-dev/index.md)
- [Repository maintenance](../../docs/internal/maintain/index.md)
- [Quality gates](../../docs/internal/pollenomics-dev/quality-gates.md)
- [Documentation integrity](../../docs/internal/pollenomics-dev/documentation-integrity.md)

## Parameter reference coverage

The [LegacyVegetation 2025 coverage guide](docs/parameter-references/legacyvegetation.md)
connects attributed parameter metadata to the optional BOKE coverage consumer,
with literal row identity, uncertainty labels and unresolved physical units.

## Swedish Chronology Decision Records

Use the `source-register` extra. Supply the governed Swedish native and
normalized source roots, the registered Parquet and its trusted digest, the
matching retained pollen screen, and the authorized policy, capture and DOI
records. The authority directory uses the layout of the Swedish source-use
review. Run from the repository root with an absent destination under
`artifacts/`.

```bash
chronology_inputs=(
  --raw-root "$chronology_raw"
  --normalized-root "$chronology_normalized"
  --register "$chronology_register"
  --register-sha256 "$chronology_register_sha256"
  --screen docs/report/source-relations/neotoma/pollen-screen/report.json
  --authority "$chronology_authority"
  --capture-sha256 "$chronology_capture_sha256"
  --output artifacts/swedish-chronology-decision-records
)
python -B -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_review.publication publish "${chronology_inputs[@]}"
python -B -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_review.publication verify "${chronology_inputs[@]}" \
  --trusted-manifest-sha256 "$chronology_manifest_sha256"
```

The private decision table and figure retain model alternatives for nine
registered dataset sequences. The endpoint ledger holds sample-level point
support within `[0,100)` and `[100,350)` calendar BP and records where uniform
whole-model assignments lose support. The separate historical comparison
reapplies the retained candidate-screen rule to seven datasets and traces
point-slot changes. Verification reopens the authorized source evidence and
recomputes each peer. Chronology selection, a joint age distribution, and
mixing remain unresolved. Keep the emitted peers within the source-use boundary.
