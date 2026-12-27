# Swedish-centred grid and site atlas

[Open the atlas](index.html) · [Layer manifest](layer-manifest.json) · [Fixed-cohort review figure](review-figures.svg) · [High-quality review figure](review-figures-high-quality.svg) · [Caption data](caption-data.json)

This bounded atlas shows 26 published Swedish-centred whole-degree LandClim II
modeled cells over 25 native windows. Their 650 cell-window statuses include
available values, missing support and an invalid result; numeric zero is kept
separate from missing. The site layer contains two PANGAEA metadata records, Kassjön outside the
centre-selected frame and Bökesjön in grid 779, and a separate Neotoma
Bökesjön record with its own native site, collection and dataset IDs. The
cross-provider relationship between the similarly named Bökesjön records is
unresolved; coordinates and names alone do not establish dataset identity. The site metadata layer is not a national site register and does not
turn the grid result into a local lake estimate. No lake polygon or local fit is
asserted where no source-qualified record is admitted. The separate [private
Swedish site-dossier route](../../../../docs/report/pollen-reconstruction/swedish-observed-site-profiles/README.md)
retains source-qualified owner identities and explicitly unresolved candidates;
it does not turn a name match into a cross-provider identity.

OL is modeled total open vegetation cover and AL is modeled agricultural/cereal
cover, both in percentage of the whole source cell. Change is younger minus
older window means in percentage points. A native grid window and a sample
point-age screen are different temporal supports. The Neotoma record's native rye observations use half-open `[0,100)` and `[100,350)` calibrated point-age
screens; the source does not report sample age bounds. The native taxon policy
is deliberately narrow and unreported pollen cells are not zero. The atlas
withholds KK10, HYDE and archaeological comparisons where source identity,
matched spatial and temporal support, use rights or independence have not been
qualified. No source genealogy is asserted to be independent merely because a
separate layer exists.

The review panels retain the separately sourced three-site, 228-sample pollen
prediction baseline and its 51 of 54 site-bins scored; these are not a local
LOVE result. The landscape panel derives all five latitude-band captions from
unrounded, fixed recent-cohort modeled inputs and represented full-cell area;
missing bands remain unavailable. The controls update the displayed filtered
cell support and selection. Switching quality also updates the landscape review
figure and caption to the both-high endpoint cohort; the independently frozen
three-site holdout headline remains unchanged. Coordinates are longitude and latitude in CRS84;
GeoJSON exports preserve distinct source IDs, nulls, units, BP direction and
status. A local Fiona 1.10.1 / GDAL 3.9.2 GeoJSON read-write-read check retained
the 26 grid and three source-record geometries and their source properties,
including all window values, refused/null cells and the Neotoma unresolved
link. GDAL moved the GeoJSON top-level feature `id` into an `id` property and
filled some previously absent optional properties with null; consumers must use
the retained `id` property after conversion. A separately marked synthetic
unresolved-geometry control retained a null geometry and unavailable status.
Waterbody geometry and qualified local fits are unavailable rather than
invented layers. Source and output hashes are recorded in the manifest.

The grid and site metadata are from Fyfe, Ralph M.; Githumbi, Esther; Trondmann,
Anna-Kari; Mazier, Florence; Nielsen, Anne Birgitte; Poska, Anneli; Sugita,
Shinya; Woodbridge, Jessie; LandClimII contributors; and Gaillard, Marie-José
(2021), *A full Holocene record of transient gridded vegetation cover in Europe*,
[PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The point-age rye
pollen source is the Neotoma Paleoecology Database and European Pollen Database;
Marie-José Gaillard-Lemdahl contributed the pollen and Anna-Kari Trondman the
selected LANDCLIM chronology. See the [native pollen account](../../pollen-reconstruction/native-cereal-window-witness/README.md)
for source notices, identification and limitations.

With locked development dependencies, regenerate to a new destination:

```sh
uv sync --locked --group dev
uv run python -m bijux_pollenomics_dev.landscape_history.landclim.atlas_publication \
  --repository . --destination artifacts/swedish-grid-atlas
```

The command refuses an existing destination. Its source and publisher checks
are not an atomic snapshot or authentication of every transitive dependency.
Interactive behavior can be inspected by opening `index.html` directly; no
network requests are needed for the atlas layers. Cell-history links refer to
the neighbouring published histories in a complete repository release.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The admitted source records support the displayed modeled grid windows, three source metadata records and the finite point-age pollen summary, conditional on their identified owners.

**Unsupported claim.** The atlas does not establish Swedish land-area coverage, local lake reconstructions, source-window and sample-age equivalence, causal land-use history or independent ecological validation.

**Actual verification performed.** Source identities, cell-window support and publication replay are checked; browser controls, distinct site and grid denominators, true zero, unavailable values and geometry round trips are checked on the retained release.

**Remaining input or review.** Qualified waterbody geometry, local site dossiers, source-matched KK10 and independent land-use evidence remain unavailable. Resolver: source, geometry and scientific custodians. Reopen when: permitted source-qualified layers and matched support are available.

**Cause category.** data|source rights|qualified review

**Consequence.** Missing layers and unmatched comparisons must not be treated as zero, a national census, or independent evidence.

**Precise next acceptance route.** Qualify source and usage rights, align time and spatial supports and publish linked site-specific evidence before enabling those layers.

**Negative or refused result.** Waterbody geometry, local fits and KK10 comparison are explicitly unavailable; a source point does not inherit a modeled cell as its local estimate.

**Matched denominator.** Twenty-six source cells over 25 windows; three source metadata records (including two whose relationship is unresolved); the separate historical holdout has 3 sites, 228 samples and 51 scored of 54 site-bins.

Retained evidence: [layer manifest](layer-manifest.json), [review figure](review-figures.svg), [caption data](caption-data.json).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.
<!-- scientific-verification-and-limits:end -->
