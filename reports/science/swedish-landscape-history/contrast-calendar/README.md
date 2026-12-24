# Contrasts between published Swedish-centred grid windows

[Contrast table](contrast-calendar.csv) · [Recent transition matrix](transition-matrix.svg) · [Source and calculation receipt](receipt.json)

This account compares published modeled LandClim II REVEALS means on 26
Swedish-centred whole-degree cells. It retains all 24 adjacent native-window
comparisons for open land (OL) and agricultural/cereal cover (AL), including
unavailable comparisons. Two longer contrasts are declared in advance:
0–100 versus 350–700 BP, and 0–100 versus 2700–3200 BP. Values are younger
minus older in percentage points. They are differences of window means, not
annual observations or rates; no annual rate is estimated. BP is relative to
1950. The published youngest window is historical source support, not a
contemporary survey.

The matrix shows seven adjacent comparisons across the eight most recent
source windows. Circle means increase, square decrease, diamond exact tie,
and cross unavailable. Its rows identify a grid and metric; transition T1
is the youngest pair. Exact signs are conditional on the represented modeled
means. Missing windows remain gaps. The table records source bounds, unequal
window durations, source statuses, grid identities and the counts of earlier
observed changes sharing each grid's latest direction.

For the latest OL contrast the fixed eight-window roster has 21 eligible
cells: 11 decreases and 10 increases. The changing endpoint-pair support has
24 eligible and two unavailable cells: 13 decreases and 11 increases. These
are different support rules, not evidence of 250 separate annual observations.
On the fixed roster, the number of the six earlier OL transitions sharing each
cell's latest direction ranges from one to five. The `turning` rows describe
where *signs of consecutive window-mean changes* differ, or state a tie, gap
or older-boundary censoring. They do not identify an exact ecological onset or
establish synchrony. Shared inputs and joint temporal uncertainty are not
resolved.

For a prespecified illustrative boundary of 1750 CE (200 BP), both 350–700
and 700–1200 BP are wholly preindustrial; 100–350 BP straddles that boundary.
The table compares the latest and that preindustrial pair on their **same 22
cells** using represented full-cell area weights. The modeled OL changes are
−5.539195 and +4.805191 percentage points respectively; the corresponding
AL changes are −1.639569 and +0.254383. This is a support-matched comparison
of window means, not a causal or national land-area result.

The published youngest grid window cannot be equated to a common terminal
calendar or to a raw [0,100) BP sample screen without matched contributing
sample identities and collection dates. Both outcomes remain explicitly
unsupported in the table. A separate bounded point-age example uses Bökesjön
Neotoma site 28872, collection 39241, dataset 54001 and chronology 38422:
samples 552391 and 552390 have source point ages 10 and 59 calibrated years
BP. Their age bounds and collection date are not reported. The four integer
lower-endpoint events describe a 100-year half-open screen over these two
owners; they are not the gridded LandClim input roster or evidence of age
precision. Negative endpoints in that finite demonstration are mathematical
boundary controls, not evidence of future collection.

The modeled grid source is Fyfe, Ralph M.; Githumbi, Esther; Trondmann,
Anna-Kari; Mazier, Florence; Nielsen, Anne Birgitte; Poska, Anneli; Sugita,
Shinya; Woodbridge, Jessie; LandClimII contributors; and Gaillard, Marie-José
(2021), *A full Holocene record of transient gridded vegetation cover in
Europe*, [PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The separate
[Bökesjön point request](../../pollen-reconstruction/bokesjon-pilot/regional-point-reveals/request.json)
and its raw Neotoma source are identified by SHA-256 in the receipt. The
source is the Neotoma Paleoecology Database and European Pollen Database;
the pollen contributor is Marie-José Gaillard-Lemdahl and the selected
LANDCLIM chronology contributor is Anna-Kari Trondman. See the
[Bökesjön source notice](../../../../data/neotoma/raw/bokesjon-core-sources/README.md)
for CC BY 4.0 and additional attribution notices. These checks do not authenticate the underlying provider, validate pollen dates or
establish independent vegetation accuracy.

With locked development dependencies installed, regenerate into a new
destination from the repository root:

```sh
uv sync --locked --group dev
uv run python -m bijux_pollenomics_dev.landscape_history.landclim.contrast_publication \
  --repository . --destination artifacts/contrast-calendar
```

The command refuses an existing destination and removes its own partial files
on handled failures. Abrupt interruption can leave a partial directory.
Source and calculation-owner byte identities are checked before and after;
this is not an atomic snapshot or authentication of every transitive runtime
dependency.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** Published modeled window means support the reported conditional grid-level contrasts and explicitly enumerated support counts.

**Unsupported claim.** These contrasts do not establish national coverage, observed annual rates, precise ecological turning dates, or equivalence between the youngest modeled window and a raw sample screen.

**Actual verification performed.** Retained source bytes and calculation owners were checked, the published table and figure were regenerated, and independent controls checked raw-cell values, finite sample identities, support and refusal cases.

**Remaining input or review.** Matched contributing sample identities, collection dates and joint temporal uncertainty are unavailable for the requested terminal-window and timing interpretations. Resolver: source and chronology custodians. Reopen when: matched source ownership and qualified temporal uncertainty are available.

**Cause category.** data|assumption|qualified review

**Consequence.** The source-defined youngest window and changes of modeled means cannot be promoted to common-calendar observations or resolved ecological synchrony.

**Precise next acceptance route.** Bind a permitted, source-qualified roster of contributing samples and collection dates, and evaluate temporal uncertainty before making stronger timing claims.

**Negative or refused result.** Common-calendar and raw zero-to-100-BP equivalence remain unsupported; missing and tied comparisons are retained rather than assigned a direction.

**Matched denominator.** The source frame has 26 grid cells; the latest open-land comparison uses 21 fixed-roster or 24 available-pair cells, while the preindustrial comparison uses a common 22-cell roster.

Retained evidence: [contrast table](contrast-calendar.csv), [figure](transition-matrix.svg), [receipt](receipt.json).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->
