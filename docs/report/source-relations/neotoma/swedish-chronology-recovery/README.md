# Swedish chronology evidence recovery

This account identifies source-screen gaps in the retained Neotoma edition. It does not select a chronology, recover missing ages, establish independent basins, authenticate original acquisition, or admit an LRA sample. The [Swedish source register](../swedish-source-register/README.md) is the prerequisite: it retains 5,926 source samples, including 5,764 assigned to Sweden and 162 separately unassigned query members. This review uses the assigned Swedish screen only; it is not a national census.

The retained screen has 98 source sites and 5,764 samples before its necessary pollen/count/age rule. After the rule, 5,011 samples at 77 sites remain preliminary candidates and 753 samples are refused. Of the 98 sites, 21 lose all 664 of their samples, 35 lose 89 samples in total, and 42 lose none. These are source-screen outcomes, not calibrated chronologies or model admission. The source observations for withheld samples remain available in the private review; a count candidate is not an admitted pollen denominator.

Age-only source comparability is reported separately: 5,011 samples at 77 sites have at least one comparable claim, while 753 samples and 21 sites lack one. These totals coincide with the combined screen in this frozen edition; they need not coincide when a sample has a comparable age but fails a count requirement. Neither tally selects a chronology or admits an LRA sample.

## Source-age routes and alternatives

Each of the 753 refused samples receives one route from all its sample-owned claims: 545 have no typed or numerical age, 65 have varve-only context, 54 have radiocarbon-only context, 68 have a negative refused point and 21 have a nonnegative point refused because a bound is negative. Missing age, a missing age object and observed zero remain distinct. Secondary refusal reasons and all source claim IDs remain attached. Unknown source combinations are retained as unresolved rather than forced into these five categories.

There are 91 negative-BP claim rows on 89 of the refused samples. Eight additional negative alternatives belong to eight screen candidates and must not be counted as rejected samples. Across the assigned frame, 753 samples have no comparable claim, 4,396 have one and 615 have two; the latter occur at seven source sites. Comparable claims are leads, not independently selected age models.

Sandsjön has 127 refused samples and Krontjärnen has 65. Their retained downloads contain an age object for each sample with null age, bounds and type, alongside recorded depths and observations. Native and normalized occurrence counts agree at 127 and 65 respectively; all four age fields are explicitly null in each record. The private sample and unit tables distinguish an omitted age field, explicit null, an empty array and present records, with no occurrence loss asserted only after exact reconciliation. Each unit's chronology and control row is an unidentified null placeholder with a `missing_source_identifier` orphan. Their presence does not supply a dated control or a depth-to-age mapping. No separately qualified depth table for either site has been identified or compared in this review; no chronology-recovery decision is selected. The original download, projected source payload and orphan rows are retained together in the private evidence; a missing source field is not attributed to transformation without evidence. Other chronology controls include conflicting source variants: the primary projection's canonical row is not a scientific selection, and the review reconciles all recorded variants against the retained native control claims.

The sample waterfall includes a partial-loss example: Styggtjärnen has 78 source samples, three refused, and sample `neotoma:sample:172711` has source depth 201 with no asserted depth unit and a negative refused point. Its source observation remains available, but no age or chronology is imputed from the depth.

## Evidence priorities and limits

The private dependency sheet groups shared source review items once and records their dependent source sites and samples. An affected source site is not necessarily a distinct physical basin or a site that will be recovered. A sample that also lacks required count evidence is not counted as recovered by an age decision alone. Conditional upper bounds count only samples whose other observed screen requirements are satisfied, and count a completely lost source site only when at least one of its refused samples meets that condition. The display orders these bounds by source sites and then sample records, with stable identifiers breaking ties. These are possible screen gains, not feasible acquisitions, achieved recovery or scientific admission. Shared-dependency controls retain all dependants without double counting.

No qualified acquisition-cost budget, physical-core independence, recent paired-window gain or regional recovery effect is established by these retained inputs. The priority review leaves those fields unknown and does not issue a budget ranking. Unknown dimensions are not scored as zero. Chronology selection and sample-window decisions remain with [#2116](https://github.com/bijux/bijux-pollenomics/issues/2116) and [#2117](https://github.com/bijux/bijux-pollenomics/issues/2117). The delivered [count-balance account](../swedish-count-balance/README.md), [chronology controls](https://github.com/bijux/bijux-pollenomics/pull/2282) and [sample/count ownership controls](https://github.com/bijux/bijux-pollenomics/pull/2284) establish their stated source checks; they do not admit an original terrestrial denominator or select a scientific chronology. Evidence-owner links identify responsibility and do not imply that an issue remains open.

## Private products and reproduction

The command requires separate private count, metadata and chronology authority in one decision context. It checks the assigned Swedish sample roster and native age/count correspondence before analysis; it preserves reviewer and source-class refusals rather than overriding them with a historical grant. Separately verified historical rights can support their stated private scope when current public responses are unavailable. Site names come from the authorized detached metadata projection. These internal grants do not establish public redistribution or completed attribution. The command writes a new mode-restricted directory under the repository's ignored `artifacts/`; it does not publicly release source rows. `age-recovery.csv`, `sample-waterfall.svg`, `site-chronology.csv`, `age-claims.jsonl`, `chronology-evidence.jsonl`, `depth-count-observations.jsonl`, `blockers.csv` and `evidence-priorities.html` retain the requested review and its source references. `manifest.json` records the command, repository HEAD, source and register hashes, units, support counts, owner-custody status and product digests. Repository HEAD identifies the data checkout; it is not independent authentication of executing code or a clean checkout. A directory without its manifest is incomplete.

With the locked `source-register` extra installed, set `NEOTOMA_RAW`, `NEOTOMA_RELATIONAL`, `POLLEN_SCREEN`, `SWEDISH_REGISTER` and `REGISTER_SHA` to the separately retained source artifacts and their actual register digest. Set `SOURCE_AUTHORITY` to the retained authority directory and `PUBLIC_CAPTURE_SHA` to its independently pinned public-capture digest, as described in the [source-use account](../swedish-source-use/README.md). From the repository root:

```sh
mkdir -p artifacts/swedish-chronology-recovery
UV_PROJECT_ENVIRONMENT=artifacts/swedish-chronology-recovery/python \
UV_CACHE_DIR=artifacts/swedish-chronology-recovery/uv-cache \
uv run --frozen --no-default-groups --package bijux-pollenomics-dev --extra source-register \
  python -m bijux_pollenomics_dev.source_completion.swedish_age_recovery.publication \
  --repository . --raw-root "$NEOTOMA_RAW" --relational-root "$NEOTOMA_RELATIONAL" \
  --screen "$POLLEN_SCREEN" --screen-sha256 ffecf23d5f1eb9e7287b418b70a140daa1d30d8c9648672f32b37a47dbbf7b31 \
  --register "$SWEDISH_REGISTER" --register-sha256 "$REGISTER_SHA" \
  --authority "$SOURCE_AUTHORITY" --capture-sha256 "$PUBLIC_CAPTURE_SHA" \
  --output artifacts/swedish-chronology-recovery/review
```

The retained relational manifest SHA-256 is `6f6777a40b67bd0704eb1a982f19e6d451cad0d6e4a41dfebf5e3f28be33105b`; the raw manifest SHA-256 is `248dc5c1a8aedc441484f2c0a5d4bc54317329aa4fb96f4a3a16f8cec80c947d`. The first register serialization used `bd5a94a57196551f9b9cace8c865e2af25e85ec6f8ba97b4bd8b661c7cbfd296`. The selected register is caller-pinned; its query capture is not independently rerun by this review. The manifest records its query, membership and availability identities. Register bytes, selected source members, screen decisions, native sample/age/observation membership, chronology models and distinct control payloads including conflict variants are checked before output. Repeated identical control occurrences across downloads are not asserted to be independent or multiplicity-preserving. Later source editions need their own reconciliation and must not inherit these numerical regression targets automatically.

## Whole-site source review

The whole-site route reviews each of the 21 source sites whose 664 samples were
excluded by the retained screen. The 89 exclusions at partially retained sites
remain a separate contextual population; the 5,011 screen candidates are not
selected chronologies. The review records each site's finite public-metadata
search and unresolved core linkage. Missing search results are not proof that
no other evidence exists, and a source lead is not a permission grant.

The private `period-gains.csv` and index enumerate the maintained published
source-window design with its literal bounds and units. Each reports the
new sites and levels demonstrated by this review, alongside unresolved support
and separate chronology-refusal counts. A site with any refused chronology is
counted once in that refusal category. Zero demonstrated gain does not assert
historical absence or bound future recovery, and the period labels do not
assign an unresolved sample to a calendar window.

The private tables and age-depth panels retain authorized native values and
units, source-model notes and unassessed depth support. A position inside a
source-noted range is not an approved chronology. Repeated reported depths
remain distinct controls: rounding and source linkage are unresolved. Published
laboratory lists can be leads for a determination, but core, depth, material and
calibration still require review; interpolated sample ages are not independent
laboratory dates. Synthetic anchor and missing-year examples demonstrate
sensitivity only and do not establish an anchor for any site.

The retained Kroktjärnen varve source contains a source-noted depth limit and
distinct controls at a shared reported depth. The private review preserves those
controls separately and does not interpolate or equate the source limit with
an approved chronology. Sandsjön and Krontjärnen still lack a qualified
same-core age assignment. Their public source leads do not resolve that binding.

Public Lund date lists provide candidate laboratory leads for Kroksjön
([Dates XII](https://doi.org/10.1017/S0033822200004550)) and Halsjön
([Dates XIII](https://doi.org/10.1017/S0033822200011553)). Some retained native
depths do not fall within the corresponding published sample intervals, so
matching age or laboratory labels alone does not establish the same depth or
core. Lake Sännen also needs its pollen and radiocarbon core relationship
resolved. These leads neither authorize redistribution of external values nor
select a model. The review records no newly selected dated samples; before and
after screen counts remain the same in this edition.

Literal source-label matches are candidates for cereal review, not an approved
taxonomic classification. A missing label match is not a measured zero or an
exhaustive absence. Separate count, metadata and chronology decisions govern
which fields may be retained in the private output. The public account does not
redistribute external tables or grant public use of the source observations.

With the source paths and source-use pins described above, and a separately
prepared site-by-site search review and its SHA-256 in `SEARCH_REVIEW` and
`SEARCH_SHA`, and the separately pinned reviewed-scope tuple digest in
`SCOPE_SHA`, run the private producer from the repository root:

```sh
uv run --frozen --no-default-groups --package bijux-pollenomics-dev --extra source-register \
  python -m bijux_pollenomics_dev.source_completion.swedish_whole_site_recovery.publication \
  --repository . --raw-root "$NEOTOMA_RAW" --relational-root "$NEOTOMA_RELATIONAL" \
  --screen "$POLLEN_SCREEN" --register "$SWEDISH_REGISTER" --register-sha256 "$REGISTER_SHA" \
  --authority "$SOURCE_AUTHORITY" --capture-sha256 "$PUBLIC_CAPTURE_SHA" \
  --search-review "$SEARCH_REVIEW" --search-sha256 "$SEARCH_SHA" --scope-sha256 "$SCOPE_SHA" \
  --output artifacts/swedish-chronology-recovery/whole-site-review
```

The producer obtains current decisions for the distinct field uses and writes a
new restricted directory. Its CSV tables, site panels, review records and
manifest can be checked with `read_review` in the corresponding reader module.
This readback checks consistency with the retained records; an unsigned,
self-consistent bundle does not independently authenticate its source or grant
additional authority. A caller-pinned scope describes a reviewed interpretation;
its digest does not authenticate that review or prove its bounds follow from a
source note. No recovered chronology, fitted model or scientific
admission is asserted by the output.

## Whole-model chronology decisions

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

The private decision table and figure account for all registered Neotoma
samples assigned to Sweden, retaining available model alternatives and explicit
refusals. The manifest reconciles the
registered site, collection-unit, dataset and sample counts, reports country
exclusions, and records datasets with no registered samples separately. A site
identifier does not establish independent physical-site identity. The retained
screen outcome and current source-owner disposition are distinct; neither is a
scientific chronology decision. The endpoint ledger holds sample-level point
support within `[0,100)` and `[100,350)` calendar BP and records where uniform
whole-model assignments lose support. The separate historical comparison
reapplies the retained candidate-screen rule to seven datasets and traces
point-slot changes. Verification reopens the authorized source evidence and
recomputes each peer. Chronology selection, a joint age distribution, and
mixing remain unresolved. Keep the emitted peers within the source-use boundary;
private analysis authority is not a grant of public distribution rights.
Multiple source claims for one sample and model withhold the whole model from
endpoint and paired-support calculations, even when only one point is
comparable. No duplicate sample/model claims were found in the retained source
edition's reviewed model memberships; this must be recomputed for later inputs.

## Whole-model source-panel sensitivity

The separate scenario producer reassesses count, metadata and chronology uses
under the `swedish-chronology-scenarios` purpose. It preserves coherent
dataset-and-model alternatives, source-owner witnesses, failed comparisons and
collection-unit reference refusals. Its manifest retains Swedish-assigned and
unassigned source populations separately. The historical cereal lookup is an
unreviewed source-label sensitivity; its reported-pollen panel is not the
original terrestrial pollen sum or a vegetation-cover estimate. No result
selects a chronology or supplies an age posterior. Mixing and surface-slice
duration require independently qualified physical evidence.

Using the source paths and pins above, a separately pinned historical lookup,
and optional reviewed historical reference, run the private producer:

```sh
python -B -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_scenarios.publication \
  --repository . --raw-root "$NEOTOMA_RAW" --normalized-root "$NEOTOMA_RELATIONAL" \
  --register "$SWEDISH_REGISTER" --register-sha256 "$REGISTER_SHA" --retained-screen "$POLLEN_SCREEN" \
  --policy "$SOURCE_AUTHORITY/neotoma-policy.html" \
  --capture-receipt "$SOURCE_AUTHORITY/current-public-dataset-comparison.json" \
  --trusted-capture-sha256 "$PUBLIC_CAPTURE_SHA" --public-responses "$SOURCE_AUTHORITY/public-downloads" \
  --historical-records "$SOURCE_AUTHORITY" --historical-lookup "$HISTORICAL_LOOKUP" \
  --historical-lookup-sha256 "$HISTORICAL_LOOKUP_SHA" --output artifacts/swedish-chronology-scenarios
```

The `age-switches.csv`, `endpoint-witnesses.csv`, `sign-stability.svg` and
manifest are private review products. Repeat the command against the same
output with `--verify-manifest-sha256 "$SCENARIO_MANIFEST_SHA"` to reassess the
source uses and compare each reopened peer with a fresh reconstruction. A
matching source or historical witness does not establish original acquisition,
approve the lookup, or authorize public redistribution.

The endpoint-support witness retains each model's complete sample and claim
roster; the transition table distinguishes support in one, both or neither
source-point alternative, and withholds comparisons when a model is ambiguous.
These are point-rule assignments, not evidence that an unreported age or taxon
is absent. Model selection remains unresolved unless independently justified.

The private sensitivity includes a synthetic equal-layer triangular depth
kernel. Its two invented accumulation rates illustrate how a hypothetical
surface layer can attenuate a sharp transition. A zero-radius control preserves
the source, and a declared hiatus prevents transfer across that boundary. These
are row-normalized numerical exercises; they are not mass-conserving sediment
transport, estimated mixing depths or observations from two
physical cores. The sample-bearing dataset refusal table identifies where this
transaction does not bind a physical core, sampled interval, dated accumulation
relation, or independent mixing and hiatus evidence; it does not assert that
such evidence cannot exist elsewhere.
