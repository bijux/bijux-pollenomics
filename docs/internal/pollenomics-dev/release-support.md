---
title: Release Support
audience: maintainer
type: explanation
status: canonical
owner: bijux-pollenomics-dev-docs
last_reviewed: 2026-10-14
---

# Release Support

Release support connects an accepted repository revision to explicit package,
artifact, documentation, and scientific-claim evidence. It does not publish by
itself and does not turn a green software build into scientific readiness.

## Two Independent Questions

| Question | Governing evidence |
| --- | --- |
| Can this revision produce publishable software artifacts? | version resolution, package build, metadata, license assets, artifact guard, and install smoke |
| Can this revision use the proposed product language? | repository truth posture, claim audit, product contracts, scientific reviews, exclusions, and active refusals |

Both can pass, both can fail, or they can disagree. A technically publishable
wheel may accompany a product that must retain qualified language. A strong
evidence release can still be blocked by a version mismatch or malformed
distribution. Archive checks read bounded regular members without extracting
or executing them; source-distribution metadata and wheel file records do not
replace independent build and installed API/CLI checks.

```mermaid
flowchart LR
    Revision["accepted revision"] --> Software["software release evidence"]
    Revision --> Claims["scientific and product claim evidence"]
    Software --> Decision{"declared release posture"}
    Claims --> Decision
    Decision -->|both satisfied| Eligible["eligible for selected publications"]
    Decision -->|claim limit remains| Qualified["publish software with bounded language"]
    Decision -->|release contract fails| Blocked["retain refusal and correct owner"]
```

## Maintainer-Owned Release Checks

| Module or route | Establishes | Does not establish |
| --- | --- | --- |
| `release.version_resolver` | version derived from package metadata and Git identity | that artifacts were built from the intended revision |
| `release.publication_guard` | filenames and embedded Name/Version match the requested publishable version; wheel RECORD hashes, sizes and complete member inventory agree | installed behavior, platform compatibility or external publication success |
| `release.license_assets check` | package legal copies match root authorities | a new licensing decision |
| `docs.badge_sync check` | managed badge blocks match declared metadata | package availability on an external registry |
| package build and smoke routes | wheel and source distribution build and install under their declared checks | scientific evidence sufficiency |
| documentation strict build | configured site renders from the revision | deployed Pages identity or claim truth |

The resolver uses a static project version first, then Hatch. If both are
unavailable, its Git fallback requires the requested project metadata to match
the captured commit, a clean tracked and untracked tree, and a matching version
tag pointing at that exact commit. Conflicting or invalid matching tags are
refused; equivalent tag versions are normalized using PEP 440. This stricter
fallback does not authenticate ignored files, build artifacts, static metadata
or Hatch results. If it cannot resolve a version, the resolver returns and its
CLI prints `0.0.0`; the publication guard explicitly refuses that sentinel.
Other callers must handle the sentinel themselves. The guard independently
checks prerelease and local-version permissions.

The managed release workflows consume the
[generated release configuration](https://github.com/bijux/bijux-pollenomics/blob/main/.github/release.env).
Its configured distribution sets are:

| Release surface | Configured distributions |
| --- | --- |
| Artifact build | `bijux-pollenomics`, `pollenomics`, `bijux-pollenomics-lra` |
| PyPI | `bijux-pollenomics`, `pollenomics`, `bijux-pollenomics-lra` |
| GHCR | `bijux-pollenomics`, `pollenomics` |

`bijux-pollenomics-dev` remains outside these publication sets. Configuration
describes an available route; it does not establish a built, qualified or
published distribution. Change the generated selection through the accepted
upstream `bijux-std` configuration and refresh its downstream copy.

The host extra `bijux-pollenomics[lra]` requires a separately installed engine.
The host extra, developer distribution and developer `dev` extra all declare
the engine range `>=0.1.5,<0.3`. The host has no required engine or developer
dependency; its `lra` extra provides optional engine discovery. The engine has no
required or optional dependency on the host, developer distribution or alias.
The alias requires the host. The developer distribution requires the host and
engine. Workspace metadata and the distribution audit check these declared
directions; the host may optionally discover the engine through any extra, and
extras may compose other extras of the same distribution. Dependency audits
cover the source roots of all four distributions.
The [distribution account](https://github.com/bijux/bijux-pollenomics/blob/main/reports/architecture/lra-distribution.md)
records the local wheel installation proof and its platform/version scope.
The [PyPI release gate](https://github.com/bijux/bijux-pollenomics/blob/main/packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/lra_reference/release_gate.py)
requires actual-R certification and native-parity artifacts for the exact
release revision. A retained local R result or a green unit test cannot
replace those same-revision CI artifacts.

## Release-Facing Review Order

Review broad posture, then the narrow gate that owns the proposed statement:

1. [repository product model](../../report/repository_product_model.md);
2. [repository credibility dashboard](../../report/repository_credibility_dashboard.md);
3. [repository truth posture](../../report/repository_truth_posture.md);
4. [repository claim audit](../../report/repository_claim_audit.md);
5. relevant source, animal, atlas, or publication review;
6. [repository final release refusal](../../report/repository_final_release_refusal.md).

The credibility dashboard records a fixed set of editorial indicators with
support, refusal, unavailable and invalid outcomes. Its average summarizes
those dimensions. The final-release refusal includes a standing publication
hold and the review needed to lift it for a particular claim and release.

`bijux-pollenomics adna-release-readiness --species "Canis lupus familiaris" --json` checks species
components and exercises synthetic atlas and ranking contracts. A failed
component exits with status 1. The diagnostic leaves publication evidence
unassessed, including when its component checks pass.

The retained atlas chronology and author optimizer diagnostic captures
preserve six named release assessment files with distinct historical and
current byte identities. The optimizer capture also records the two
command-line diagnostic files. The historical source comes from each declared
retained Git revision. The current source is checked against its reviewed
bytes. Reading these products provides no current execution or numerical
reproduction evidence.

If a refusal still blocks final language, neither README polish nor a passing
package build closes it. Strengthen the governing evidence or retain the
qualified claim.

## Pre-Publication Packet

| Packet member | Required identity |
| --- | --- |
| revision | branch or tag, commit SHA, clean accepted tree, and verification run |
| release set | selected package names and intended external surfaces |
| version | requested tag and resolved version for every selected distribution |
| artifacts | wheel, source distribution, SBOM, checksums or retained Actions artifact identities |
| repository checks | exact focused and release-wide commands, results, and warnings |
| scientific posture | active qualifications, exclusions, refusal surfaces, and approved wording |
| publication outcome | PyPI, GHCR, GitHub release, and docs states recorded independently |

Do not rebuild an untracked local approximation after approval and call it the
same release. Publication lanes consume the staged artifacts associated with
the accepted revision and version.

## Scientific Candidate Evidence

The target scientific release is `v0.2.0`. Its identifier does not close source,
method, user or publication gates. Keep one accepted revision and one artifact
set across the following evidence, recording a failure or unknown explicitly.

| Surface | Required evidence and current limit |
| --- | --- |
| Source and rights | Exact capture/source identities, permitted use, counts, chronology, basin and parameter admission; source requests retain unresolved inputs. |
| Four-country science | Country-specific eligible inputs, LRA outputs, development comparisons and independent measured vegetation; [country status](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/country-evidence-status.md) retains the current refusals and unadmitted comparisons. |
| Method correspondence | Source-bound publication profiles and numerical/uncertainty scope; [method correspondence](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/method-correspondence.md) distinguishes numerical parity from scientific validation. |
| Package installation | Matching host, alias and engine artifacts, legal assets, optional-engine discovery and installed API/CLI tests on supported platforms; source-checkout execution is a separate check. |
| Report reproduction | Exact publisher namespace plus independent owner inputs/certificates and two-lane whole-tree equality; [report ownership](https://github.com/bijux/bijux-pollenomics/blob/main/reports/architecture/ownership.md) retains unresolved custody. |
| Reader and application delivery | Current exported documents, built local routes and browser/provider/export behavior, followed by actual collaborator use and deployed revision evidence where claimed. |
| Qualified review | Claim-specific scope, version identities, reviewer qualifications and returned decisions; review questions are prepared questions, not received approval. |

Run the complete repository and release-specific matrix on the final stable
candidate after affected focused checks. Preserve earlier receipts with their
actual source and platform identities; do not relabel them as final-candidate
verification. Any scientific refusal keeps the corresponding full-release
claim open even when software artifact checks pass. External publication also
requires the release operator's separate authorization.

## Direct Release Stops

- [repository generated output policy](../../report/repository_generated_output_policy.md)
- [repository governance artifact review](../../report/repository_governance_artifact_review.md)
- [repository final release refusal](../../report/repository_final_release_refusal.md)
- [animal publication release gate](../../report/animal_publication_release_gate.md)

Each stop names its own scope. Report it as passed, failed, blocked, or not run;
do not collapse several stops into an unqualified “release ready” label.

The canonical release-evidence decision also checks every required count
reconciliation. An `unavailable` count is unknown, and a `refused` count is
inadmissible under its recorded reason; neither is a reported zero. Passing
gates, including independently attested gates, cannot turn these rows into
`verified_complete`. The decision names each affected reconciliation in its
reason codes. An unrelated reduced-scope decision cannot waive an unresolved
required count. Resolve the source evidence or explicitly govern a narrower
release scope before seeking approval.

Counts also do not override a required bundle's scientific release posture.
The release assessor reads manifest-bound `release_metadata.json` and retains
explicit classification or propagation refusal reasons in its decision. Missing
or malformed release posture fails validation; an unrelated reduced-scope
blocker cannot waive an explicit refusal.

## Retained v0.1.8 Publication Preparation

This section preserves the earlier `v0.1.8` preparation record. It is not the
current scientific candidate acceptance or evidence of external publication.
Use the configured per-destination package sets above for a current release.

The planned release identifier is `v0.1.8`, with changelog date `2026-09-08`.
The dated entries in the three package changelogs are prepared release notes;
the root changelog records repository changes by pull request. Neither is
evidence that a tag, registry upload, or deployment exists. The
actual publication timestamps must remain those recorded by each destination;
do not backdate them to match the changelog.

Before executing the post-merge publication sequence:

1. Confirm PR #199 is merged and record its accepted `main` commit. Reconcile
   that commit with the reviewed local candidate and its passing required
   checks; a green run for an earlier PR head is insufficient.
2. Retain the exact report-rebuild, test-partition, documentation, browser,
   artifact, and scientific-refusal evidence for the accepted revision. A
   ten-minute timeout is a ceiling, not a passing performance measurement.
3. Confirm authority for each intended external write. Merging, creating and
   publishing the tag, deploying documentation, and publishing the selected
   release surfaces are separate actions.
4. Verify `v0.1.8` does not already identify another commit or immutable
   published distribution. Create the release tag only on the accepted commit;
   never move an existing release tag or substitute different artifact bytes.
5. Build and verify distributions from that tag. All three packages derive
   their versions from Git through `hatch-vcs`; no handwritten version bump is
   required. A pre-tag `0.1.8.devN` build is diagnostic only and must not be
   renamed or uploaded as `0.1.8`.

After those conditions are met, the release operator can dispatch the existing
workflows. Dispatch release workflows **from `v0.1.8`**, not from a later moving
`main`, and supply `release_tag=v0.1.8` and `enabled=true`. The tagged workflow
uses the configuration committed at that tag, not the current matrix above:

| Historical release surface | Configured distributions |
| --- | --- |
| v0.1.8 artifact build | `bijux-pollenomics`, `pollenomics` |
| v0.1.8 PyPI | `bijux-pollenomics`, `pollenomics` |
| v0.1.8 GHCR | `bijux-pollenomics`, `pollenomics` |

That tag does not configure the engine or its source-verification command. An
engine release requires an eligible tag whose own committed configuration
includes the engine and its source gate, and the required same-revision
evidence. Keep `bijux-pollenomics-dev` out of the public package set. The
individual dispatches
are `release-pypi.yml` (with `mode=artifact`), `release-ghcr.yml`, and
`release-github.yml`. Record each
run and its built wheel, source distribution, SBOM, and destination identities.
Do not enable replacement of an existing GitHub release as a routine retry.

Documentation deployment is separately dispatched through `deploy-docs.yml`
after the merge. Record its source SHA, strict-build result, Pages artifact,
deployment URL, and observed atlas build identity. If using `main`, confirm its
resolved SHA still matches the intended publication revision. A local preview
or package release does not establish deployed documentation parity.

Use the prepared package changelog entries as the release-note authority and
retain their qualifications. Use the root PR history to find related repository
changes, rather than treating it as a versioned release announcement. The current
manual GitHub release dispatch exposes only tag,
enabled state, and build matrix; a custom release-notes path is available to
reusable callers or configuration, not as an undeclared dispatch input. Review
the resulting notes before claiming that the prepared narrative was published.
Do not describe ecological classifications, migration/causation, unavailable
sources, or independent scientific approval more strongly than their bound
release evidence permits.

## Partial Publication And Recovery

A release can be partial because package and documentation surfaces publish
independently. Record successful surfaces and failed surfaces without implying
rollback where an external registry is immutable.

| Failure | Safe recovery |
| --- | --- |
| version or artifact mismatch | rebuild from the intended tag; never rename an artifact to bypass the guard |
| PyPI already contains the version | reconcile the immutable publication; create a new version for changed bytes |
| GHCR or GitHub publication fails | retry against the same staged artifact and release identity when supported |
| docs deployment fails | separate site build evidence from Pages publication evidence and retry the failed boundary |
| scientific refusal remains | publish only language that the accepted posture supports or defer the affected claim |

See [verification and release](../maintain/gh-workflows/verification-and-release.md)
for workflow triggers, artifact construction, external identities, and
cross-surface reconciliation.
