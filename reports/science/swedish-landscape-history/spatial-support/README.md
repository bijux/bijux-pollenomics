# Spatial support for Swedish land-use context

The [numerical balance](evidence.json) relates 26 published one-degree LandClim grid locations to the three retained native KK10 Nordic slices at 8000, 4050 and 100 BP. These are modeled source grids and point labels, not individual lake reconstructions or a Swedish census. It keeps whole source area, valid and missing native area, the Swedish administrative-polygon intersection, its valid and missing portions, and outside-administration area separate. Results use square metres and unit land-use fractions.

The native coordinate centers admit 12 × 12 five-arcminute centers inside each selected one-degree cell. Edges are inferred as half the center spacing, rather than read from a separately qualified native bounds variable. The source centers are snapped to this inferred lattice by at most 3.56 × 10⁻¹⁴ degrees in this retained sample; a half-pixel displacement is refused and requires geometric overlay, not reused indices. The retained native latitude/longitude **datum has not been independently qualified** against the administrative boundary's CRS84 coordinates. Every intersection and physical-area result here is therefore conditional on their coordinate compatibility.

At each point label, 14 of the 26 grid cells have 144 valid native values and 12 have missing native values. The 3,744 native pixel geometries per slice comprise 3,075 inside, 342 outside and 327 intersecting the administrative polygon boundary. A missing native value remains missing; it is not labelled water. The outside-administration area is not classified as foreign land or water. There is no qualified native land mask or historical shoreline, so a Swedish terrestrial intersection, actual coastal land area and lake-scale support are unavailable. The boundary-pixel examples retain native sample indices and coordinates for each intersected grid, including border grid 1434 and coastal grid 779, without declaring their unknown water or land status.

The pixel areas and administrative intersections use the same spherical-radius and densified-edge convention as the existing country-weight consumer. Summed inferred pixel areas are checked against its one-degree areas; the largest absolute administrative residual in this sample is approximately 10.42 m², below the declared consistency tolerance of one millionth of whole-cell area. This is a numerical reconciliation check, not a bound on datum, coastline or scientific geometry error. No inferred source-pixel overlaps occur under the aligned partition. Native finite values contribute to the source-area total; missing areas are kept separately rather than filled with zero.

For each row, the evidence provides an area-weighted whole-cell KK10 fraction only when all 144 pixel values are present. It also gives a conditional range for the administrative-polygon fraction, allowing each pixel's modeled land use to occupy any location consistent with its whole-pixel fraction; missing pixels range over their physically possible unit fraction. These are conditional allocation bounds, not observed subpixel maps. Source-model fractions, administrative geometry and unresolved coordinate compatibility must not be interpreted as a domestic land-only estimate. The [country-allocation account](../country-allocation/README.md) gives the corresponding exact within-cell construction and joint-category limitations.

For each point label, equal-pixel and area-weighted ranks of the 14 complete cells have a maximum displacement of zero in this retained sample, with grid identifier used to break ties. That result does not establish equivalence for missing cells, other dates or a different spatial frame. A synthetic latitude-gradient control exposes a difference under unequal pixel areas, while a uniform field is invariant.

HYDE release identity, country-code correspondence, intended-use rights and the Swedish terrestrial mask remain unresolved. Consequently there is no admitted HYDE native layer here, and neither a border/coastal HYDE discrepancy nor a three-source domestic overlap is claimed. The actual intersection of available masks must be computed before a matched comparison; equal marginal coverages are insufficient. The controls exercise 60% and 60% supports with only 20% common area, zero overlap, disjoint 30/70 transfer of an extensive quantity under an explicit uniform-density assumption, duplicated atomic support and missing-value refusal. They do not establish the real source's subpixel distribution or permissions.

Regenerate from a complete checkout with the locked geometry extra:

```sh
UV_PROJECT_ENVIRONMENT="$PWD/artifacts/geometry-env" uv sync --locked \
  --package bijux-pollenomics-dev --extra landscape-geometry --no-dev --python 3.11
mkdir -p artifacts/spatial-support
PYTHONPATH=packages/bijux-pollenomics-dev/src:packages/bijux-pollenomics/src \
  artifacts/geometry-env/bin/python -m bijux_pollenomics_dev.landscape_history.landclim.spatial_source_support \
  --repository "$PWD" > artifacts/spatial-support/evidence.json
```

The producer checks retained native-sample, boundary, source and loaded calculation-owner byte identities before and after analysis and rejects mixed-checkout owners. Those checks do not authenticate the source or establish the datum. Recorded runtime versions qualify the reproducibility of this implementation.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** Under the stated coordinate and inferred-edge assumptions, the retained source pixels and administrative-polygon intersections balance to the reported numerical tolerance across 26 grids and three point labels.

**Unsupported claim.** The results do not establish Swedish land-only coverage, native water masks, a common HYDE support, historical shorelines, matched pollen windows or local vegetation truth.

**Actual verification performed.** Retained native and country-source bytes were checked; pixel sums were reconciled against the existing country-area owner, with shifted-grid, overlap, missing-value, zero-support and weighted-gradient controls.

**Remaining input or review.** Native datum, terrestrial masks, historical shoreline and HYDE release, country-code and rights evidence remain unresolved. Resolver: source and geometry custodians. Reopen when: qualified native coordinate, mask and exact-release evidence supports the requested comparison.

**Cause category.** comparability|data|assumption|access/rights

**Consequence.** Administrative overlap, source fill and outside-polygon area cannot be relabelled domestic land, water or foreign land.

**Precise next acceptance route.** Qualify the source datum and permitted native land masks, reconcile HYDE country cells, and compute common space-time support before comparing scenario values with pollen results.

**Negative or refused result.** Missing native pixels and unavailable domestic terrestrial and HYDE support remain explicit; no source mean is produced for an incomplete full-cell support.

**Matched denominator.** Twenty-six published modeled grid locations, 144 inferred source pixels per cell and three retained native point labels; no national site or land inventory is implied.

Retained evidence: [spatial balance](evidence.json), [native source receipt](../kk10-native/native-receipt.json), [conditional allocation bounds](../country-allocation/evidence.json).
<!-- scientific-verification-and-limits:end -->
