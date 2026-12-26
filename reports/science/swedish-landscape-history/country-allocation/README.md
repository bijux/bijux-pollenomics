# Within-cell allocation at the Swedish boundary

The [source-bound evidence](evidence.json) evaluates the same eight high-quality modeled cells in both 100–350 BP and 0–100 BP. It uses the existing country-weight producer's intersection of each one-degree cell with a retained Swedish administrative polygon. This polygon includes inland water and is not an independently qualified land-only mask. A modeled whole-cell cover fraction does not identify where that cover lies within the cell. The calculation asks what the reported country-intersection mean could be if all placements consistent with those whole-cell fractions were possible.

Conditional on the computed polygon areas and the printed source percentages, the outward-rounded change ranges are approximately **−4.4093 to −2.6240 percentage points for rye (Secale)** and **−32.5822 to +4.7002 percentage points for open land (OL)**. Thus the rye direction remains negative under these allocation assumptions, while OL can have either direction. The independent AL range is approximately −6.1077 to −0.7115 percentage points. The ranges are marginal: their endpoints do not imply that endpoints for different categories can all occur together. They are not uncertainty intervals, historical measurements, land-only estimates or a national census.

For whole-cell area 1, category share `p`, represented fraction `f`, and represented category mass `m`, nonnegative inside and outside masses require `m ≤ p`, `m ≤ f`, `m ≥ 0`, and `p − m ≤ 1 − f`. Therefore `max(0, p + f − 1) ≤ m ≤ min(p, f)`. Both endpoints are attainable: distribute the target category with the selected endpoint inside and the remainder outside, then fill the remaining inside and outside capacities with the complementary category. For several disjoint categories, the implementation verifies every category's inside and outside capacities and that their combined inside masses leave a feasible residual. It constructs a complete joint allocation for each reported group endpoint. Simultaneous marginal endpoint requests are checked together and refused when they exceed shared area. These are exact finite-mass statements, conditional on an arbitrarily divisible cell, and do not establish physical locations.

The receipt retains the native source tokens, coordinates, source and quality locators, country-boundary and calculation-owner identities, binary64 area inputs, and exact rational allocation witnesses for every cell and window. It partitions OL into Secale, `AL − Secale`, and `OL − AL`; the remainder is non-OL. Independently printed `Cerealia.t` is retained for comparison, not silently substituted for `AL − Secale`: their difference is nonzero in 10 of 16 rows, with maximum absolute discrepancy `2 × 10⁻¹⁴` percentage points. This is a difference between printed values, not a bound on source measurement or rounding error.

Arithmetic after the existing floating-point area computation uses exact fractions. Displayed endpoints are rounded outward to binary64. The source decimals are treated as the reported values, and the existing spherical polygon calculation has no established geometric error bound; neither source rounding nor boundary uncertainty is quantified by these ranges. Older and younger allocations are allowed to vary independently, so an individual category's change endpoints can be attained under the stated model; real temporal or ecological constraints could narrow them. Different category extrema are not claimed jointly attainable. No within-cell observation, historical coastline, terrestrial mask or physical station identity is inferred.

To regenerate the evidence in a complete checkout with the locked geometry extra:

```sh
UV_PROJECT_ENVIRONMENT="$PWD/artifacts/geometry-env" uv sync --locked \
  --package bijux-pollenomics-dev --extra landscape-geometry --no-dev --python 3.11
mkdir -p artifacts/country-allocation
PYTHONPATH=packages/bijux-pollenomics-dev/src:packages/bijux-pollenomics/src \
  artifacts/geometry-env/bin/python -m bijux_pollenomics_dev.landscape_history.landclim.country_allocation_evidence \
  --repository "$PWD" > artifacts/country-allocation/evidence.json
```

The reader checks the byte identities of the retained archive, quality, source, country boundary and source-code owners before and after the computation. It refuses a loaded calculation owner from a different checkout. Recorded Shapely, GEOS, pyproj and PROJ versions qualify the numerical geometry; those checks establish neither source authenticity nor geographic truth.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The reported interval endpoints are sharp under the declared whole-cell mass, computed polygon areas and independently variable allocations for the eight matched modeled cells.

**Unsupported claim.** These intervals do not measure historical subcell vegetation, quantify source or geometry uncertainty, identify terrestrial-only support or establish a national trend.

**Actual verification performed.** The existing country-weight and source-quality consumers were replayed against retained inputs; exact endpoint witnesses and synthetic joint-feasibility, full-support and zero-support controls were checked.

**Remaining input or review.** Boundary error, historical shorelines, land-only geometry, temporal dependence and source rounding distributions remain unresolved. Resolver: geometry and scientific-data custodians. Reopen when: qualified masks, uncertainty and temporal constraints are available.

**Cause category.** comparability|assumption|data

**Consequence.** A marginal OL endpoint cannot be combined with a separate cereal endpoint without checking their shared area and taxonomy.

**Precise next acceptance route.** Bind qualified terrestrial intersection geometry and scientifically justified spatial and temporal constraints before interpreting these modeled conditional bounds as historical evidence.

**Negative or refused result.** Infeasible joint category endpoints and incompatible source hierarchy are refused, not silently normalized or equated to independently rounded cereal values.

**Matched denominator.** Eight paired center-selected modeled cells and their Swedish administrative-polygon intersections in two windows; not all Swedish cells or lakes.

Retained evidence: [source-bound values and witnesses](evidence.json), [source histories](../cell-histories/README.md).
<!-- scientific-verification-and-limits:end -->
