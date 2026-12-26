# Swedish recent-age source support

The retained Swedish screen contains negative calibrated BP points and
nonnegative points whose source intervals cross 0 BP. These are separate
cases: an interval is not clipped to make its point eligible. The assigned
Swedish frame has 5,764 source samples at 98 sites. In the historical screen,
68 refused samples have a negative point and 21 have a nonnegative point with
a negative bound; eight otherwise passing samples retain a further negative
refusal. The three source-labelled sites with unresolved country assignment
and their 162 samples are outside this assigned-country account.

For the three fixed transfer lakes, the producer reconciles all 273 source
samples to the frozen legacy membership: 268 selected points and five
separate negative-point leads. Three leads precede the recorded collection
year, one has no recorded collection date, and one source point falls after
the recorded collection year. A calendar-year comparison does not resolve
within-year ordering, authenticate a fitted age model or admit any lead to an
LRA reconstruction. Negative points remain outside the 0–100 BP window.
The private account reports the screen's site and sample support alongside a
conditional union with distinct refused negative-point leads. That union counts
source leads only; it is not an additional screen pass or a recovered cohort.

The private endpoint scenario binds one Ageröds source chronology to its full
135-sample source roster and the corresponding literal cereal-pollen
observations. One uniform +26 BP mathematical offset moves the reported 74 BP
point to the 100 BP boundary of the half-open windows. The other source points
and intervals move by the same amount. This illustrates a threshold, not a
fitted or independently supported alternative chronology. The retained
Kullaberg negative-point lead remains separately traceable in the source
account. A late collection date does not extend the KK10 annual axis, which
ends at 100 BP.

## Private products and reproduction

The private bundle contains `recent-extension.csv`, `endpoint-shifts.svg`,
`signed-frame.json`, `endpoint-scenario.json` and `manifest.json`. The CSV
retains source owners, point and interval support, screen reasons, the five
signed transfer leads, collection
year posture and explicit non-admission. The SVG labels literal source
`Poaceae (Cerealia-type)` pollen NISP counts, not a terrestrial denominator.
The source and authority records in the bundle are private; their presence here
does not grant public release, identify a complete national census or
authenticate the original acquisition.

The producer requires the reviewed Neotoma policy, the independently pinned
public-capture receipt, current response files and the reviewed historical DOI
records in one source-authority directory. Current source values must match the
retained source. Historical fallback is confined to the specifically reviewed
DOI editions and cannot bypass a current reviewer or condition refusal.
Chronology, metadata and observation use are authorized separately for their
named private purposes; a joint age/count calculation runs only after both
source-class decisions pass. Attribution and CC BY 4.0 conditions are retained
in the private manifest. No coordinate or public-export permission follows.
The conditions alone are not a completed attribution notice for sharing;
retain the authority directory and review the source and DOI notices before
any later distribution.

With the repository's retained Neotoma raw and relational inputs available,
set `SOURCE_AUTHORITY` to the separately retained authority directory. From a
clean checkout and locked development environment at the repository root:

```sh
uv run --frozen --package bijux-pollenomics-dev python -m bijux_pollenomics_dev.source_completion.swedish_recent_ages.delivery \
  --repository . --authority "$SOURCE_AUTHORITY" \
  --screen-sha256 ffecf23d5f1eb9e7287b418b70a140daa1d30d8c9648672f32b37a47dbbf7b31 \
  --protocol-sha256 046be3fa589fde3cba0d67f3d4a46f21f73a81a2dd2e089c454775affebabade \
  --capture-sha256 cb2bddcd67183acd9837734428b4633d982429fb1629d1e5781026f58e6bf493 \
  --output artifacts/swedish-recent-age-evidence
```

The command creates a new mode-0700 directory under repository `artifacts/`,
with mode-0600 files; it refuses replacement. The manifest records the exact
checkout revision, source snapshot, input pins, authority records and output
hashes. A checkout revision alone does not authenticate the executing Python
environment or the original source acquisition. The verified retained-frame CSV has SHA-256
`99e73c1a9629f1f487d880d2818b71fcbf7b53b9562260af645f30300d33253e`;
the endpoint SVG has SHA-256
`33f52b70b4b4d1eb29705fb49b9c6c29e86e0c19c5343b41a4185d4ecbad99c0`.
Later source editions require their own reconciliation and product hashes.
