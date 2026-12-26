# Swedish chronology evidence recovery

This account identifies source-screen gaps in the retained Neotoma edition. It does not select a chronology, recover missing ages, establish independent basins, authenticate original acquisition, or admit an LRA sample. The [Swedish source register](../swedish-source-register/README.md) is the prerequisite: it retains 5,926 source samples, including 5,764 assigned to Sweden and 162 separately unassigned query members. This review uses the assigned Swedish screen only; it is not a national census.

The retained screen has 98 source sites and 5,764 samples before its necessary pollen/count/age rule. After the rule, 5,011 samples at 77 sites remain preliminary candidates and 753 samples are refused. Of the 98 sites, 21 lose all 664 of their samples, 35 lose 89 samples in total, and 42 lose none. These are source-screen outcomes, not calibrated chronologies or model admission. The source observations for withheld samples remain available in the private review; a count candidate is not an admitted pollen denominator.

## Source-age routes and alternatives

Each of the 753 refused samples receives one route from all its sample-owned claims: 545 have no typed or numerical age, 65 have varve-only context, 54 have radiocarbon-only context, 68 have a negative refused point and 21 have a nonnegative point refused because a bound is negative. Missing age, a missing age object and observed zero remain distinct. Secondary refusal reasons and all source claim IDs remain attached. Unknown source combinations are retained as unresolved rather than forced into these five categories.

There are 91 negative-BP claim rows on 89 of the refused samples. Eight additional negative alternatives belong to eight screen candidates and must not be counted as rejected samples. Across the assigned frame, 753 samples have no comparable claim, 4,396 have one and 615 have two; the latter occur at seven source sites. Comparable claims are leads, not independently selected age models.

Sandsjön has 127 refused samples and Krontjärnen has 65. Their retained downloads contain an age object for each sample with null age, bounds and type, alongside recorded depths and observations. Each unit's chronology and control row is an unidentified null placeholder with a `missing_source_identifier` orphan. Their presence does not supply a dated control or a depth-to-age mapping. No separately qualified depth table for either site has been identified or compared in this review; no chronology-recovery decision is selected. The original download, projected source payload and orphan rows are retained together in the private evidence; a missing source field is not attributed to transformation without evidence. Other chronology controls include conflicting source variants: the primary projection's canonical row is not a scientific selection, and the review reconciles all recorded variants against the retained native control claims.

The sample waterfall includes a partial-loss example: Styggtjärnen has 78 source samples, three refused, and sample `neotoma:sample:172711` has source depth 201 with no asserted depth unit and a negative refused point. Its source observation remains available, but no age or chronology is imputed from the depth.

## Evidence priorities and limits

The private dependency sheet groups shared source review items once and records their dependent source sites and samples. An affected source site is not necessarily a distinct physical basin or a site that will be recovered. Chronology selection, sample-window assignment, pollen count balance and source-use rights are separately unassessed. A sample that also lacks required count evidence is not counted as recovered by an age decision alone. Shared-dependency controls retain all dependants without double counting.

No qualified acquisition-cost budget, physical-core independence, recent paired-window gain or regional recovery effect is established by these retained inputs. The priority review therefore leaves those fields unknown and does not issue a budget ranking. This is a specific refusal, not evidence that all priorities have equal value. Chronology selection and sample-window decisions remain with [#2116](https://github.com/bijux/bijux-pollenomics/issues/2116) and [#2117](https://github.com/bijux/bijux-pollenomics/issues/2117); count balance remains with [#2133](https://github.com/bijux/bijux-pollenomics/issues/2133). Reopened [#1368](https://github.com/bijux/bijux-pollenomics/issues/1368) and [#1369](https://github.com/bijux/bijux-pollenomics/issues/1369) retain additional chronology-selector and count/taxon controls. This account does not resolve those issues.

## Private products and reproduction

Per-source redistribution rights are unassessed. The command writes a new mode-restricted directory under the repository's ignored `artifacts/`; it does not publish source rows. `age-recovery.csv`, `sample-waterfall.svg`, `site-chronology.csv`, `age-claims.jsonl`, `chronology-evidence.jsonl`, `depth-count-observations.jsonl`, `blockers.csv` and `evidence-priorities.html` retain the requested review and its source references. `manifest.json` records the command, repository HEAD, source and register hashes, units, support counts, owner-custody status and product digests. Repository HEAD identifies the data checkout; it is not independent authentication of executing code or a clean checkout. A directory without its manifest is incomplete.

With the locked `source-register` extra installed, set `NEOTOMA_RAW`, `NEOTOMA_RELATIONAL`, `POLLEN_SCREEN`, `SWEDISH_REGISTER` and `REGISTER_SHA` to the separately retained source artifacts and their actual register digest. From the repository root:

```sh
mkdir -p artifacts/swedish-chronology-recovery
uv run --frozen --package bijux-pollenomics-dev --extra source-register python -m bijux_pollenomics_dev.source_completion.swedish_age_recovery.publication \
  --repository . --raw-root "$NEOTOMA_RAW" --relational-root "$NEOTOMA_RELATIONAL" \
  --screen "$POLLEN_SCREEN" --screen-sha256 ffecf23d5f1eb9e7287b418b70a140daa1d30d8c9648672f32b37a47dbbf7b31 \
  --register "$SWEDISH_REGISTER" --register-sha256 "$REGISTER_SHA" \
  --output artifacts/swedish-chronology-recovery/review
```

The retained relational manifest SHA-256 is `6f6777a40b67bd0704eb1a982f19e6d451cad0d6e4a41dfebf5e3f28be33105b`; the raw manifest SHA-256 is `248dc5c1a8aedc441484f2c0a5d4bc54317329aa4fb96f4a3a16f8cec80c947d`. The first register serialization used `bd5a94a57196551f9b9cace8c865e2af25e85ec6f8ba97b4bd8b661c7cbfd296`. The selected register is caller-pinned; its query capture is not independently rerun by this review. The manifest records its query, membership and availability identities. Register bytes, selected source members, screen decisions, native sample/age/observation membership, chronology models and distinct control payloads including conflict variants are checked before output. Repeated identical control occurrences across downloads are not asserted to be independent or multiplicity-preserving. Later source editions need their own reconciliation and must not inherit these numerical regression targets automatically.
