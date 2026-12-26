# Swedish source pollen at native depths

The private observed-profile producer gives every site in the frozen Swedish
source register a table and a native-depth figure. It uses the
[count and denominator owner](../../source-relations/neotoma/swedish-count-balance/README.md)
and [source-use boundary](../../source-relations/neotoma/swedish-source-use/README.md).
Missing chronology, basin radii, productivity parameters and reconstruction
readiness do not suppress permitted measured pollen values.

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
  --output artifacts/swedish-depth-profiles
```

The output directory must be absent beneath an existing ordinary repository
`artifacts/` parent. The producer binds that parent inode before preparing peers
and refuses a replaced or redirected parent. Directories are private and files
are mode `0600`. The isolated Arrow environment keeps Parquet dependencies out
of the general developer environment.

Open `artifacts/swedish-depth-profiles/index.html` locally. Each source site has:

- `observations.csv`: actual observation identities, literal units and decimal
  tokens, native depths, reader decisions, denominator status and explicit
  unreported channel cells;
- `observed.svg`: independent native-channel scatter panels with no lines
  joining observations; recorded zeros are hollow circles and unreported cells
  are crosses;
- `samples.csv` and `status.json`: the complete source sample frame, depth
  support, original sample order, class and age-panel blockers;
- `cereal-episodes.csv` and `event-strips.svg`: explicit unavailable event
  dispositions while cereal definitions, reporting and chronology conventions
  remain unresolved. These files do not manufacture an episode or farming date.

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

Approved-age panels require applicable sample chronology and pooling decisions.
Cereal endpoints, same-horizon cereal co-detection, recurrence, persistence,
first-evidence intervals and witness-removal sensitivities additionally require
the relevant taxon and reporting definitions. They remain explicitly unavailable
here; the historical `26 / 4 / 9` endpoint and `1,387` lookup-row examples are not
newly certified by a depth-only plot. The existing native observation IDs and
sample keys are retained for those separately governed checks. Neither a source
point age nor a first observed grain establishes the start of farming.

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

An independent fold of the actual site CSVs reconciled every original accepted
count-ledger observation identity, owner, numeric token, literal unit and reader
status. It checked 609 private peer hashes and modes, 101 SVGs and 130,879 finite
native-pollen markers. The remaining 39,157 original occurrences are not literal
native pollen. There are 288,052 explicitly unreported channel cells and no
recorded zero occurrences in this source replay; the controlled zero case is
separate. Twenty source profiles require native depth-order reconciliation and
are shown as scatter observations without connected trajectories.

The private bundle manifest SHA-256 is
`9ef9f177c97dbaea3d3bcd7fcb2b3a3a8007ecb5c7261b9c7c36ee612a0fef5f`.
These values identify this source and producer replay; refreshed input editions
must report their own accounting. The private products and native inputs are
not committed as public measurement data.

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
