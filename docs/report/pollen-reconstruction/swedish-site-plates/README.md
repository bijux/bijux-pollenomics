# Early Swedish source observation plates

This private presentation route adds printable observation plates to the
[registered site dossiers](../swedish-observed-site-profiles/README.md). It shows
literal source pollen values at their documented native depths. It does not
select a chronology, reconstruct vegetation, or establish a fully measured or
modelled site. Approved-age, regional REVEALS, local LOVE and recent-change
panels remain explicitly unavailable. Complete accounting of those panels is
not a completed scientific reconstruction.

The current pinned register edition
`bd5a94a57196551f9b9cace8c865e2af25e85ec6f8ba97b4bd8b661c7cbfd296`
contains 101 registered source sites: 98 assigned to Sweden and 3 with
unassigned country. This is the retained registered-source frame, not an
all-Sweden census or proof of national source completeness. Country assignment,
source membership and independently verified physical-site identity remain
separate qualifications.

## Read a plate

Each source site has `plates.pdf`, `plates.svg`, `figure-data.csv` and
`plate.html`. The HTML route links a separate accessible table for each panel.
Every plotted mark and source-age/status text has a stable row link; the CSV
and tables also retain rows whose depth or value cannot be plotted. A source
sample without a reported observation or age remains an explicit unavailable
row rather than disappearing. Exact source tokens, native owner chains and
source locators remain in the tables and CSV.

Filled circles indicate positive recorded values. Open circles indicate explicit
recorded zero. Crosses below the zero axis indicate unavailable or unreported
values, not zero. No lines connect observations across missing cells. Dataset,
collection-unit, literal channel, native unit and depth-unit groups stay
separate. An axis label prefixed by `≈` is abbreviated for space; its exact token
remains in the table. These labels do not estimate original measurement precision.

A source-age claim is shown with its own source/model identity and unit where
permitted. It is not an approved calendar-age axis. A chronology refusal does
not suppress separately permitted native-depth observations. A count refusal
produces a sample-owned status without exposing denied occurrence/channel
identities. Neither permission class grants the other. If an upstream owner
reports a supported scientific result, this early renderer refuses rather than
silently relabelling that result unavailable without consuming its bound product.

The figures preserve distinct spatial and measurement roles: source-native
pollen units and depth, conditional source age, and unavailable regional/local
cover and recent contrast. No pollen percentage is substituted for vegetation
cover, and no unqualified cross-scale subtraction is made.

## Generate the private peers

Use the existing dossier command and its independently reviewed source-authority
pins. Add the isolated `site-plates` extra and the following flags:

```bash
uv sync --frozen --package bijux-pollenomics-dev --extra dev \
  --extra source-register --extra site-plates --no-default-groups --python 3.11
# Add these arguments to the observed-profile publication command:
# --site-dossiers --site-plates
# --plate-browser "$CHROME_OR_CHROMIUM_EXECUTABLE"
# --plate-cache artifacts/swedish-plate-print-cache
# --output artifacts/swedish-observation-plates
```

Both output and print-cache destinations must be absent beneath an ordinary
repository `artifacts/` parent. The browser is explicitly selected from an
existing installation; the producer does not download or install one. A private
browser profile prints the same offline vectors used by the SVG. The PDF
normalizer checks A4 dimensions, exact page count, vector resources, embedded
font and portable companion-row links, then removes time-dependent metadata.
The bundled DejaVu font has a pinned binary and full redistribution notice in
`font-notice.txt`. The manifest records the selected browser/runtime and
executing presentation-source hashes; these are bounded custody observations,
not a whole-machine execution attestation.

The source transaction reassesses count, metadata and chronology uses through
their existing maintained owners. Source/authority and presentation bytes are
rechecked before publication. Data-bearing peers remain private: directories
are mode `0700`, files `0600`. Existing private grants do not establish public
permission for counts, coordinates or these combined source products. This
public reader contains no native data export.

## Scientific limits and representation checks

These are early native-depth plates. The supplied owner products do not
establish an actual site with every requested measured/modelled panel. A
synthetic layout fixture can exercise a complete set of representation states;
it cannot satisfy that actual complete-site criterion. Source acquisition
identity, physical-core independence, approved taxonomy and denominator,
chronology selection and fitted-model validity remain with their source owners.
No vegetation accuracy or completed national reconstruction is inferred.

Controls compare SVG/PDF marks to companion CSV rows, distinguish zero,
unreported, undated and failed-fit states, preserve long Swedish names, and
check printable vectors and deterministic metadata. Equivalent HTML tables
have captions, column/row headers, keyboard row links and labelled focusable
horizontal scroll regions. Mechanical browser DOM/accessibility-tree/keyboard
checks and documented representation questions do not constitute an independent
human comprehension study or an actual screen-reader application trial. Those
human and full-site scientific acceptance limits remain explicit.
