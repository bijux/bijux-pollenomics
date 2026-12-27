# Swedish source pollen at native depths

The private observed-profile producer gives every site in the frozen Swedish
source register a table and a native-depth figure. It uses the
[count and denominator owner](../../source-relations/neotoma/swedish-count-balance/README.md)
and [source-use boundary](../../source-relations/neotoma/swedish-source-use/README.md).
Missing chronology, basin radii, productivity parameters and reconstruction
readiness do not suppress permitted measured pollen values.

The optional private site dossiers retain every registered site, including a
parent without sampled children and a source record with unresolved country.
Each dossier lists its own collection units and datasets, source-use status,
retained screen outcomes and sample-owned source-age witnesses. Published grid
and geometry candidates remain conditional source associations; a named source
age is not an approved chronology. Where matched distance, overlap, period or
data ancestry has not been established, comparison and numerical subtraction
remain unavailable rather than being filled with a zero or a neighbouring site.

The display retains the **literal native pollen channels**, with each dataset,
collection unit and source unit separate. A native `Secale cereale` label can be
inspected directly; it is not promoted into an approved multi-source rye or
cereal crosswalk. Other cereal-type and open-vegetation definitions remain
unresolved under their taxonomy and reporting reviews. These are source pollen
values, not reconstructed vegetation cover or completed ecological-class
fractions.

## Reproduce the private bundle

Use a physical repository checkout containing the identified retained Neotoma
raw and relational inputs. Supply the frozen register and the independently
pinned source-authority capture. The same current-public correspondence and
separate dated historical DOI licence checks used by the count owner apply.
The capture pin is supplied from the reviewed receipt, not derived from an
arbitrary replacement file.

```bash
export UV_PROJECT_ENVIRONMENT="$PWD/artifacts/observed-profile-python"
export UV_CACHE_DIR="$PWD/artifacts/observed-profile-uv-cache"
uv sync --frozen --package bijux-pollenomics-dev --extra dev \
  --extra source-register --no-default-groups --python 3.11
uv run --no-sync python -m \
  bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles.publication \
  --repository . \
  --raw-root data/neotoma/raw/neotoma_pollen_dataset_downloads \
  --normalized-root data/neotoma/relational \
  --register "$SWEDISH_REGISTER" \
  --register-sha256 "$SWEDISH_REGISTER_SHA256" \
  --retained-screen docs/report/source-relations/neotoma/pollen-screen/report.json \
  --policy "$SOURCE_AUTHORITY/neotoma-policy.html" \
  --capture-receipt "$SOURCE_AUTHORITY/current-public-dataset-comparison.json" \
  --trusted-capture-sha256 "$SOURCE_CAPTURE_SHA256" \
  --public-responses "$SOURCE_AUTHORITY/public-downloads" \
  --historical-records "$SOURCE_AUTHORITY" \
  --historical-lookup-sha256 \
    5727ed9f735436aa6c806368be0bf1f39402c4f84575cb94562e8c879b6bb057 \
  --historical-reference "$HISTORICAL_WITNESS_ARCHIVE" \
  --historical-reference-sha256 \
    4f8859a78454b11ed808c7b43d326c97727515dfadc54f0354b9f067e1760bb3 \
  --site-dossiers \
  --output artifacts/swedish-depth-profiles
```

The output directory must be absent beneath an existing ordinary repository
`artifacts/` parent. The producer binds that parent inode before preparing peers
and refuses a replaced or redirected parent. Directories are private and files
are mode `0600`. The isolated Arrow environment keeps Parquet dependencies out
of the general developer environment.

Open `artifacts/swedish-depth-profiles/index.html` locally. Each source site has:

- `index.html` and `dossier.json`: the private registered-site route, source
  owner tree, current source-use outcomes, retained screen timeline, source-age
  and endpoint witnesses, conditional published context and explicit blockers;

- `observations.csv`: actual observation identities, literal units and decimal
  tokens, native depths, reader decisions, denominator status and explicit
  unreported channel cells;
- `observed.svg`: independent native-channel scatter panels with no lines
  joining observations; recorded zeros are hollow circles and unreported cells
  are crosses;
- `samples.csv` and `status.json`: the complete source sample frame, depth
  support, original sample order, class and age-panel blockers;
- `cereal-episodes.csv` and `event-strips.svg`: reported native-sample runs and
  isolated observations under the explicitly unreviewed historical lookup;
  unknown middle cells break runs and reversed depth order refuses a run;
- `endpoint-witnesses.csv`: sample, dataset, chronology and native occurrence
  witnesses, including explicit unknown rows where a dated sample has no
  reported direct channel. An unavailable window remains a diagnosed row.

The historical lookup pin identifies the retained candidate report, not a
reviewed cereal definition. The optional private witness archive is independently
pinned and only its scientific CSV members are read. No archive control or backlog
text is interpreted. Omit both archive flags when no reference comparison is
requested; source-owned observations and endpoint accounting still run.

The bundle also contains a complete site inventory, sample-depth inventory,
private index and checksum manifest. The manifest binds the generating command,
repository revision, register, native inputs, source-use authorities and output
hashes. Repository revision identifies `HEAD`; it does not independently attest
a clean checkout or the executing installed code.

## Interpretation and controls

Depth is the source midpoint in centimetres under the documented Neotoma
analysis-unit contract retained by the chronology-quality owner. Explicit
contradictions in any documented depth-unit alias refuse depth plotting. Missing
or invalid depth remains in the sample inventory with its precise reason.
Native sample order is retained; decreasing or mixed depth order requires
reconciliation. A scatter panel does not fit a stratigraphic trajectory or
connect gaps.

Each dataset contributes only its own reported channel roster. An omitted cell
is **unreported**, not an implicit measured zero; another dataset cannot supply
its channel. Repeated occurrences are retained separately and never silently
summed. Integer, digitized and fractional source values retain their literal
units and reader dispositions. A fractional source value may be visible as a
reported source value while remaining refused as an integer count. Original
measurement precision is not recovered from a JSON numeric token.

The tables carry reported sums by exact unit as source-accounting support.
These sums are not original terrestrial pollen effort or a stopping protocol.
The terrestrial denominator and percentage fields remain null, and no
vegetation-cover column is created. Pollen percentages cannot be copied into
cover fields. Source acquisition authenticity, physical-core independence and
national completeness remain unproved.

Latitude is reduced to the requested `55–58`, `58–61`, `61–64` and `64–67°N`
bands under a **separate coordinate-use authority**. A geometry must lie wholly
within a band in declared WGS84. Sites at or north of `67°N`, south of `55°N`,
crossing a boundary or lacking qualified geography remain explicitly accounted
for. Exact coordinates are not exported. SE-assigned and unassigned-country
populations remain separate in each band. A coordinate refusal does not remove
permitted depth counts.

## Historical endpoint and sequence accounting

Approved-age panels and pooled comparisons still require applicable chronology
and pooling decisions. A separate source-point replay reproduces the pinned
historical review without pretending those decisions or a cereal crosswalk are
approved. It retains literal native pollen labels, integer NISP candidates and
the exact historical source-name/ID/unit lookup. Every candidate report decision
remains `needs_discussion`; its broad historical labels must not be interpreted
as accepted ecological or cultivated-cereal classes.

For SE-assigned sources only, the declared historical convention uses fully
qualified nonnegative source point ages under calendar or calibrated BP models,
with younger `[0,100)` and older `[100,350)` windows. Native sample IDs link each
observation to its own dataset and chronology. A source interval is never clipped
to an endpoint, a different dataset cannot donate its chronology, and alternative
models remain separate. Ancient-only detections cannot enter a recent endpoint.
All 25 declared historical windows remain present for every eligible model,
including models whose samples are entirely older than the displayed frame.

The `historical-profile-windows.csv`, `endpoint-pairs.csv` and
`historical-site-endpoints.csv` peers preserve exact witnesses and classify both,
older only, younger only, neither or unresolved. `reported_direct_nisp` is null
when no direct channel was reported; `direct_row_sum_nisp` is a separate
historical arithmetic checksum and its empty sum is not a measured zero. The
historical lookup's rye and other labels are compared at the same native sample
and source analysis-unit key separately from window-only co-detection. Shared
depth, source key or window does not establish a physical horizon, taxonomic
nesting or simultaneous cultivation.

Endpoint sensitivities count native observation records and distinct samples,
not independent determinations or grains. Each paired profile retains the minimum
record/sample disputes removing either endpoint and its shared dataset/model
policy-dispute scenario. Physical-horizon and laboratory dependence remain
explicitly unresolved where the sources do not establish them. A sensitivity
scenario does not assert that a positive record is false.

`source-sample-persistence.csv` and `source-window-persistence.csv` give distinct
logical lower/upper completion fractions over declared samples and windows.
Unknown cells can be either zero or positive and cannot connect reported runs.
These bounds are not occurrence probabilities or continuous-presence estimates.
Calendar duration and first-evidence intervals remain unavailable without
qualified sampling, reporting and chronology assumptions; the first observed
grain never dates the start of farming.

If a chronology use is refused, permitted depth figures still publish and dated
accounting retains that refusal. The historical archive's numeric CSVs are not
parsed to bypass a current source-use refusal.

## Retained source replay

The installed producer at `8f0ae4f2a` reproduced the frozen register SHA-256
`bd5a94a57196551f9b9cace8c865e2af25e85ec6f8ba97b4bd8b661c7cbfd296`:
101 source sites, 106 dataset owners, 5,926 samples and 170,036 observation
occurrences. The 98 SE-assigned sites contain 5,764 samples; three
unassigned-country sites contain 162. All 5,926 samples retain a documented
source depth, and all 101 sites have a source-labelled depth figure.

| Latitude support | SE-assigned sites | Unassigned-country sites |
| --- | ---: | ---: |
| 55–58°N | 65 | 1 |
| 58–61°N | 17 | 0 |
| 61–64°N | 8 | 0 |
| 64–67°N | 3 | 0 |
| At or north of 67°N | 5 | 2 |
| South of 55°N, cross-boundary or unknown | 0 | 0 |

All 21 SE-assigned sites without retained sample-owned comparable source ages
retain a usable depth sequence. Two unassigned-country sites have the same
age-support disposition. Those source-age diagnostics do not approve a
chronology or a dated comparison.

The source replay reconciled all 170,036 original observation identities,
owners, tokens and reader states against the accepted count ledger. There are
130,879 literal native-pollen occurrences, 39,157 other source occurrences and
288,052 explicitly unreported channel cells. No recorded zero occurs in this
source edition; synthetic zero controls remain distinct. Twenty profiles require
native depth-order reconciliation and are displayed without connected lines.

The independently pinned historical archive reconciles all 2,183 direct/unmatched
native datum occurrences, 9,510 age records including missing placeholders, 2,225
model/windows and 43 paired source profiles. Its regression account reproduces
1,387 SE necessary-screen direct rows and 39 paired sites: 26 both-endpoint,
four older-only and nine neither. Eight sites have a paired profile supported by
one younger positive sample; only six have one distinct younger sample when
alternative profiles are unioned. The eight-site cohort is therefore
profile-sensitive, not model-invariant independent replication. Every sample and
model witness remains available for inspection.

The manifest binds actual source authority records, command, repository revision,
input pins, reference comparison and every private peer hash. These totals apply
to this source edition and historical lookup; refreshed inputs or policies must
report new reconciled counts. Private products and source data are not committed
as public measurement data.

## Verification

The actual native replay and its source pins are reported with the delivered
manifest. Controlled tests cover explicit zero versus an unknown middle sample,
missing age and depth, reversed native order, all depth-unit aliases, repeated
occurrences, cross-owner refusal, country/latitude retention, coordinate denial
without count suppression, output modes/hashes and parent replacement. An
included and a refused measurement retain their actual count-reader decision and
source locators; candidate integer eligibility does not establish a terrestrial
denominator. The publisher writes private products only; source availability is
not permission for public release.
