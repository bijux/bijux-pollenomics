# What we established from Nordic HYDE cropland sources

We asked what the HYDE release itself reports for Nordic country cropland
before using it as model context. We retained 84 modeled totals for Denmark,
Finland, Norway and Sweden at seven native CE year labels and three source
scenarios in our [country-year table](../../docs/report/regions/nordic/hyde-country-cropland/country-years.csv).
Our [report](../../docs/report/regions/nordic/hyde-country-cropland/report.json)
pins four consumed source files by SHA-256. We read country codes from
`HYDE_country_codes.xlsx` and source totals from the scenario-specific
`cropland_c.txt` tables. We reported those totals in km² without assigning
grid cells to countries.

| Country | Base 500 CE, km² | Base 2000 CE, km² | Base 2025 CE, km² |
| --- | ---: | ---: | ---: |
| Denmark | 4,036.0 | 22,884.9 | 23,553.7 |
| Finland | 411.2 | 21,920.0 | 22,443.0 |
| Norway | 811.7 | 8,840.0 | 8,082.6 |
| Sweden | 3,082.2 | 26,022.0 | 25,235.1 |

We keep the lower and upper **scenario** columns as modeled alternatives, not
confidence limits. At 2000 CE, their four-country source totals bracket the
corresponding base totals; we do not infer that ordering for every native grid
cell or year. A source-bound check of the retained native ISO mask and all 21
scenario grids now finds that the 28 country-year totals are ordered, but six
country-years have zero counts that make cellwise lower ≤ base ≤ upper
impossible. Their minimum numbers of violations are Denmark 2000: 1 and 2025:
2; Finland 2000: 2; Norway 1900: 2 and 2000: 159; and Sweden 2000: 3. These
are lower bounds, not estimates of provider error or probability intervals.
The actual retained decimal cells contain 1,858 violations across all 28
country-years; a zero-count bound of zero alone is inconclusive. The
[support consumer](../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/hyde_scenario_support.py)
checks exact source hashes and calls a trusted compiled proof checker; checker
binary custody and decimal decoding remain the caller's responsibility. The
sharpness construction uses hypothetical 0/1 supports, not the source's
retained amounts.

The [trajectory consumer](../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/hyde_trajectory_sensitivity.py)
keeps each named seven-label path distinct from hypothetical yearwise scenario
switches. All three Danish named paths have zero strict declines; at most one
switch allows one decline and at most two allow two. Swedish lower, base and
upper paths have two, two and three declines; reaching four requires at least
two switches. An exact checker and an independent enumeration of 2,187 paths
per country establish these represented-table results; they do not imply
scenario probabilities, interpolation, or independent land-use truth. The
existing historical JSON and CSV reports are unchanged by these checks.

The release's README describes `cropland_c.txt` as country total
cropland area in km² and identifies `cropland<yr>.asc` as area in km² per cell.
The [provider's HYDE dataset page](https://landuse.sites.uu.nl/datasets/)
identifies HYDE 3.5 as its 2025 release and reports 5 arc minute resolution.
The release attributes HYDE 3.5 to Klein Goldewijk, Beusen, Vander Linden and
Doelman (2025, manuscript in preparation).

## Our source-authority decision

On 26 October 2026, the user supplied the download origin: the
[Utrecht datasets page](https://landuse.sites.uu.nl/datasets/) led through
[Yoda record F45D44](https://public.yoda.uu.nl/geo/UU01/F45D44.html) to the
[vault directory `hyde35_c9_apr2025[1749214444]`](https://geo.public.data.uu.nl/vault-hyde/hyde35_c9_apr2025%5B1749214444%5D).
The user declares that all its content was downloaded into the external
`HYDE-3.5/` source directory. This establishes a **user-declared download
route and local destination**, rather than an independently verified remote
member inventory. Download origin is now recorded. No new provider request or
comparison with the current remote distribution was performed for this account.

We inspected the original local declarations in place. The root
`yoda-metadata[1749214948].json` and `original/yoda-metadata.json` are identical
3,843-byte files, SHA-256
`44dacada9b1b9ade1886bf0f2a26277a2b964afbff46f9ee64c17069f7b57b3a`.
They identify *HYDE data for the Global Carbon Budget (2025)*, metadata version
`1.0`, and CC BY-NC 4.0. The original README remains the March 2025
`hyde35_c9_base_mrt2025` declaration; the declared vault and retained scenario
directories instead carry April labels: `gbc2025_7apr_base`,
`gbc2025_7apr_lower` and `gbc2025_7apr_upper`. These names are preserved
without treating them as an authenticated release crosswalk.

The exact known consumed archive is at
`HYDE-3.5/original/gbc2025_7apr_base/zip/2000AD_lu.zip`, with an inspected
local size of **56,720,903 bytes**. We reuse its previously authenticated
archive and member hashes below; this metadata review did not rehash or
decode the ZIP, rescan the collection, or rerun a numerical consumer. Local
byte identity and a user-declared official download route provide different
evidence: neither establishes that every remote member was retained or binds
the later provider licence update to each consumed file.

Our earlier comparison used the public release description and the declarations
in the retained local files before treating any native grid as an admitted
Nordic covariate. The previously reviewed
[Utrecht catalog](https://landuse.sites.uu.nl/datasets/) identifies HYDE 3.5
for the 2025 Global Carbon Budget at five arc minutes, but that review obtained
no provider file manifest or checksums binding our local bytes to the release.
The local README calls itself `hyde35_c9_base_mrt2025`; all 48 inspected
NetCDF headers instead say `HYDE3.4 test netCDF`. We kept both declarations.
For a concrete byte anchor, our retained base 2000 CE cropland ZIP has SHA-256
`d0a762ccce3256d25c36e1c58894c6a6b05f93075006366854cc7e6176c7d09f`;
its ordinal-zero `cropland2000AD.asc` member has SHA-256
`31a74f63973886edbd2303737df2684c799caaea83af27561755e1d5da67b0c7`.
These identify our local source, not the provider's current distribution.

We retained the three distinct rights statements. The local Yoda metadata and
`License.txt` say CC BY-NC 4.0, while its README and NetCDF attributes say
CC BY 3.0. The [provider DOI record](../../docs/report/source-relations/hyde/provider-record/README.md)
retained on 29 September 2026 says CC BY 4.0 after its September update;
it has no exact-member binding to the local release.

A separately retained [17 November 2026 DataCite observation](../../docs/report/source-relations/hyde/provider-record/registry-observation-2026-11-17.json)
also lists CC BY 4.0 for DOI `10.24416/UU01-F45D44`, version `1.0`.
The 10,609-byte response has SHA-256
`5468884df7c275e007785e3108c9fc2068eab2b7b1ab5322583fb9735e1a8daa`.
Its registry update timestamp is 29 October 2026; that timestamp does not prove
a licence transition or a change to the retained release. It supplies no content
URL or exact-member checksum inventory. This dated metadata observation neither
replaces the earlier record nor resolves the local file-specific rights claims.

On 26 October 2026 the user selected the downloaded April snapshot's bundled
`original/readme_HYDE_3.5.txt`, line 15, **CC BY 3.0** statement as the project's
documented licence reference. This supersedes the earlier user selection of
the root `License.txt`; the original files remain unchanged. The declared
[April README URL](https://geo.public.data.uu.nl/vault-hyde/hyde35_c9_apr2025%5B1749214444%5D/original/readme_HYDE_3.5.txt)
identifies that reference, without a new remote-byte comparison. The root
licence/local JSON's CC BY-NC 4.0 and the user-supplied later Yoda metadata's
CC BY 4.0 remain recorded as distinct declarations. The current Yoda metadata
supplied by the user reports DOI `10.24416/UU01-F45D44`, publication
2025-06-11 11:42:01 and modification 2026-09-28 13:11:36; this account did not
independently retrieve those current fields. The selected project reference
does not establish provider-granted alternative licensing or a documented
licence change. No further email is needed solely to select that reference;
publication-specific rights must distinguish the selection from provider
confirmation for the exact retained members.

On 27 October 2026 the user confirmed sending Anneli Poska the HYDE questions
about input dependence, spatial/time semantics, scenarios and comparison design.
The source request is now recorded as sent; no reply or scientific decision has
been received. A direct HYDE-provider email is not reported sent. Existing
README units, grid dimensions, masks, category descriptions and scenario names
are available source facts; remaining requests concern unresolved semantics and
methods, rather than asking for those same descriptions again.

The retained README also advertises `input_files.zip` as Excel input files,
but that paragraph calls the product HYDE 3.3. The archive was not found at
three checked local candidates: `original/input_files.zip`,
`original/Input_files.zip` or `original/gbc2025_7apr_base/input_files.zip`.
That finite check does not establish an incomplete download or a valid current
release link. On 27 October 2026 we checked the directly derived
[April input-archive URL](https://geo.public.data.uu.nl/vault-hyde/hyde35_c9_apr2025%5B1749214444%5D/original/input_files.zip).
A bounded HEAD request returned HTTP 200 with `text/html`; one diagnostic GET
returned a 7,337-byte provider bot-check page, not a ZIP. No archive bytes were
read or acquired. The two requests took 0.48 s and 0.19 s respectively; the
response remained below the declared 64 KiB limit.

Their original headers and diagnostic remain in the external source store at
`hyde/provider-descriptions/input-archive-availability/2026-10-27/`.
The diagnostic SHA-256 is
`fec82d1473b8c36e72858107c7e7fa884b1efe2b9015cd8505b9b02a49b1cab1`;
it identifies the access response only. This route currently supplies neither
an archive-availability finding nor a release-bound input/calibration inventory.
A genuine input archive and explicit lineage statement could clarify shared
pollen/REVEALS inputs; absence of pollen references alone would not establish
independence. Existing country/grid arithmetic is unchanged, and no grid or
model was rerun.

The local ASCII grid header fixes a 4320-by-2160 source axis beginning at
longitude-like `-180`, latitude-like `-90`, with literal step `0.0833333`;
NetCDF coordinates carry degree units. Neither declaration gives a formal
datum or EPSG identity for country overlay. The ASCII `0AD` label and NetCDF
`365_day` calendar also lack a provider-specific conversion to historical
BP windows. Local headers name area in `km**2` and population in `capita`,
but do not establish which land-use categories overlap. The base, lower and
upper names are source scenarios, not probability intervals or pointwise
bounds. Our [source review](../../docs/public/pollenomics-data/sources/hyde.md)
retains the detailed axis and scenario observations.

The authenticated NetCDF inventory's 48 headers share 128 whole-day time
coordinates with units `days since 1-5-1 00:00:00` and calendar `365_day`.
The model-calendar decoder retains each source offset and interprets that axis
using a 365-day year and astronomical model-year zero. The first and last
coordinates decode to model dates −10000-05-01 and 2025-05-01, respectively;
an independent calendar calculation matched all 128. This is a conditional
arithmetic interpretation, consistent with the [CF calendar specification](https://cfconventions.org/Data/cf-conventions/cf-conventions-1.12/cf-conventions.pdf)
and [cftime's idealized-calendar convention](https://unidata.github.io/cftime/api.html).
It does not resolve the provider's historical year-zero interpretation, map
the model dates to ASCII labels or BP windows, or change the source-rights and
release refusals. Fractional-day offsets and other declarations are refused.

We independently checked that one pinned 2000 CE base-cropland ZIP member
reproduces the selected 72,576 source tokens, missing mask, numeric-zero
count and literal-axis edges. The check read all 9,331,200 source cells and
matched the retained geometry result. The [source review](../../docs/public/pollenomics-data/sources/hyde.md)
records this bounded geometry finding.
This confirms a narrow source-index calculation. It supplies no formal CRS,
country membership, cell area or historical date conversion.

We therefore admit the bounded source-reported country totals and internal
grid conservation below as **modeled-source accounting only**. We do not yet
admit a release-wide native-grid product, public cell redistribution or a
matched pollen-model HYDE comparison. The remaining
evidence question concerns provider binding of the
known files to release-specific rights, CRS, dates, units and scenario meaning;
it no longer concerns an unknown download origin. This report owns our current
decision. The declared origin does not supply a formal datum, resolve historical
year-zero or NetCDF calendar correspondence, establish category/denominator equivalence, or establish
independence from the target pollen reconstructions discussed below.

We use these modeled totals as external land-use context. They do not measure
pollen or vegetation at our study sites. We kept the source years as CE labels
and retained the 2025 column while flagging release prose that states a 2023
endpoint. The local Yoda description instead states a 2024 CE endpoint; both
it and the March README separately list extension to 2025. These inconsistent
coverage descriptions do not resolve historical calendar conventions.
The earlier local run applied the more restrictive local rights declaration to
these derived summaries. The current documented project reference is the
README's CC BY 3.0 statement above; the run's historical scope is preserved. Our [native grid-to-country check](../../docs/report/regions/nordic/hyde-country-cropland/grid-conservation/README.md)
verified 21 cropland grids at the seven selected CE labels against their
source country tables. We still need other variables and years, rights
reconciliation, chronology alignment and a matched no-HYDE/HYDE model
comparison.

To reproduce our result, run from the repository root into a new artifacts
directory:

```sh
source_store="/path/to/qualified/bijux-pollenomics-data"
PYTHONPATH=packages/bijux-pollenomics/src:packages/bijux-pollenomics-dev/src \
  .venv/bin/python -m bijux_pollenomics_dev.source_completion.hyde_country_cropland \
  --source-root "$source_store/HYDE-3.5" \
  --output artifacts/jobs/hyde-nordic-country-cropland-replay
```

We can relocate the external source root without changing its relative input
paths. Our [HYDE source review](../../docs/public/pollenomics-data/sources/hyde.md)
records the remaining release and admission conflicts.

## Local cropland context for archived LandClim agricultural cover

We subsequently completed a bounded local modeled-context calculation for
LandClim II grids 779, 830 and 880. It reused retained source bytes for five
positive CE points (500, 1000, 1500, 1700 and 1900), three HYDE source scenarios,
and the archived LandClim agricultural-land category. This establishes a
conditional arithmetic result, not admission of a comparable pollen-model
HYDE covariate or independent vegetation accuracy. We publish execution scope
and refusal counts here; the cell results remain local.

| Observed outcome | Count | Scope |
| --- | ---: | --- |
| Contexts evaluated | 45 | Three grids, five source points, three scenarios |
| Conditional contrast variants | 180 | Two spatial supports and two area denominators per context |
| Local values retained | 90 | Source ISO 752 subset; comparable estimand remains unestablished |
| Missing-quantity refusals | 90 | Every complete-cell contrast retained missing quantities as unknown |
| Future-point refusals | 18 | CE 2000 and 2025, across three grids and three scenarios |

The complete one-degree cell was partitioned into source ISO 752, other-country
and unassigned positions. The retained ISO 752 subset excludes other-country and source-ISO no-data
positions under an explicit source-country-mask assumption. A no-data value
does not establish zero cropland, sea, lake or another physical class. Known
area terms were conserved across the partitions; partial sums did not become
complete quantities. Source ISO assignment does not establish a reviewed
national boundary, and the narrower subset does not reproduce whole-cell
spatial support.

Two denominators remain distinct: source maximum available land area and source
total spherical cell area. Neither is established as equivalent to LandClim's
closed modeled vegetation denominator. Half-degree LandClim II coordinates
were treated as centers of one-degree boxes by a declared spatial scenario;
the documented northwest-corner convention for LandClim I was not transferred.
Native degree-like axes were interpreted as geographic degrees, without
admitting a formal CRS or datum. Spherical clipping retained boundary slivers
and assumed uniform allocation of source quantities within native cells.
Missing, nonpositive-denominator and impossible-capacity cases remained
refusals rather than clipped or imputed values.

For this finite scenario, documented AD 1950 BP conventions allow the five
positive CE labels to be associated with archived BP interval labels. The
point-to-window rule treats a source instant as contextual to an interval,
not its observed or time-averaged cropland. The youngest archive label does
not recover the contributing cores' actual surface dates. CE 2000 and 2025
imply negative BP and were refused rather than coerced into the youngest
interval. No year-zero or NetCDF calendar convention was inferred.

Archived AL means and marginal standard errors are stored in percentage-cover
units. The calculation checked 31-taxon closure and the AL addends, then
explicitly divided percentage values by 100. AL is the source cereal-associated
agricultural category, comprising Cerealia-type and Secale; HYDE total cropland
is broader. Our [LandClim account](landclim-paper.md) describes the archived
composition and distinguishes it from new pollen reconstructions. Category
equivalence, spatial representativeness and instant-versus-interval equivalence
remain unestablished here. HYDE lower, base and upper are scenarios, not
calibrated confidence bounds. LandClim marginal standard errors do not supply
cross-source covariance or standard errors for these contrasts. We claim no
calibrated difference interval, predictive improvement, physical pollen-model
validation or historical 1,128-record reproduction.

The native calculation exited zero. Twenty-four focused source-fixture cases
and four real command-line refusal cases reached their expected outcomes.
A separate independent consumer also exited zero: it checked all 45 contexts,
540 area-account values, 360 ratio accounts, 90 finite contrasts and 90 null
contrasts. It used a distinct spherical rectangle formula and 50-digit decimal
arithmetic for retained-token sums and ratios, with absolute tolerance
`2e-9` in each checked quantity's units plus relative tolerance `2e-10`.
Country partitions and observed-zero versus missing populations matched.
This qualifies saved conditional arithmetic, not ecological comparability or
uncertainty coverage. Both terminal receipts recorded unchanged input custody
and no surviving owned processes.

The terminal and capture receipts for this local comparison are not linked from
this account. Reusing its execution qualification requires restoring exact links
to those existing records; the account's narrative is not itself a terminal
receipt. This evidence connection does not require repeating the native
calculation or change the historical result and its conditional interpretation.

Nineteen native ASCII members were read through only the required prefixes.
Their receipts bind actual prefix hashes, literal variable-specific headers,
quantity roles, source positions and compressed archive identities. They do
not claim full-member hashes, end-of-file checks or full-member CRC verification.
The independent consumer reused the saved capture and did not read native ZIP
members again. We did not repeat the whole-country conservation calculation,
certify the complete HYDE collection or perform a new physical reconstruction.

This calculation was performed as local noncommercial exploratory analysis
under the retained CC BY-NC 4.0 declaration. Its outputs remain local; the
subsequent README-based project reference does not change that execution history. Permission
to redistribute native cells or derived cell results is not established. No
cell values, fractions, differences, area totals, maps or numerical data exports
are published by this section. LandClim output licensing does not upgrade HYDE
rights. The [provider record](../../docs/report/source-relations/hyde/provider-record/README.md)
and [maintained source review](../../docs/public/pollenomics-data/sources/hyde.md)
retain the conflicting declarations. Provider-version authority, formal
geography, category and temporal comparability, qualified source review and
public redistribution permission remain open. The finite arithmetic success
does not establish release readiness.

## Dependence on pollen reconstructions remains unestablished

The retained package README `original/readme_HYDE_3.5.txt` calls itself
`hyde35_c9_base_mrt2025` and attributes Eurasian agricultural-onset timing
and location to IMSET radiocarbon inputs, other-region onset to ArchaeoGlobe
expertise, and recent spatial allocation to ESA satellite land cover. The
retained Yoda description corroborates these declarations and adds FAO inputs.
These short descriptions do not establish the complete derivation or
calibration history of the Nordic members used in our local comparison.
They do not establish absence of shared pollen, age controls or targets.

Separately, [Githumbi et al. (2022), section 4.3](https://essd.copernicus.org/articles/14/1581/2022/#section4),
states that maps based on its second-generation REVEALS reconstruction were
being used to evaluate and revise HYDE scenarios. That primary statement
documents a possible dependence route. It does not demonstrate incorporation
into the retained release or identify which Nordic inputs were reused.

Consequently, the existing contrasts remain conditional modeled-context
arithmetic. Target independence is unestablished. An independent validation
or leakage-free HYDE-assisted comparison needs an input and calibration
inventory bound to the exact consumed release, joined to the actual target
records and prior REVEALS products. Matching only grid coordinates or holding
out a present-day row would not resolve earlier target use. This qualification
changes no source value or numerical result and requires no repeat of the
45-context calculation. It does not add an independence requirement to the
already scoped modeled-context claim.


<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** Selected Nordic source totals and grid conservation; independently checked local cropland/archived-AL contextual arithmetic with explicit support and refusal scopes.

**Unsupported claim.** A licensed native-grid product or HYDE-assisted pollen-model effect.

**Actual verification performed.** Original 84 totals/21 grids/one whole-member token check reused; actual new 45-context native consumer and independent Decimal/spherical account both exited zero. 24 source guards and four CLI refusals passed. Numerical cell outputs remain local. On 27 October 2026, one HEAD and one bounded diagnostic GET of the README-derived April input_files.zip URL returned HTTP200 HTML; the 7,337-byte bot-check response is retained, with no archive-body acquisition or availability/independence conclusion. No source grid or model rerun.

**Remaining input or review.** Country totals and selected grids conserve modeled source values, but retained file/version declarations and licences conflict; formal CRS, CE/0AD calendar, category overlap and scenario estimand are unbound. Resolver: HYDE release/licence provider and qualified geospatial/temporal reviewer Reopen when: Provider binds exact retained members to version, rights, CRS, time conversion, units and scenario meanings before matched ablation.

**Cause category.** data|assumption|comparability|access/rights

**Consequence.** Keep source scenarios as modeled alternatives, not confidence limits or measured land use.

**Precise next acceptance route.** Provider binds exact retained members to version, rights, CRS, time conversion, units and scenario meanings before matched ablation. Then update reports/science/model-use.md.

**Negative or refused result.** 90 complete-cell variants refused missing source quantities; 18 future CE-point cases refused. No matched no-HYDE/HYDE pollen ablation, ecological accuracy or common estimand admitted.

**Matched denominator.** 84 country totals and 21 source grids; new three grids × five CE points × three scenarios = 45 contexts, two supports × two denominators = 180 variants: 90 ISO752 local finite contrasts, 90 complete-cell nulls, plus 18 future-point refusals.

Retained evidence: [docs/report/regions/nordic/hyde-country-cropland/report.json](../../docs/report/regions/nordic/hyde-country-cropland/report.json), [docs/report/source-relations/hyde/provider-record/README.md](../../docs/report/source-relations/hyde/provider-record/README.md).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->
