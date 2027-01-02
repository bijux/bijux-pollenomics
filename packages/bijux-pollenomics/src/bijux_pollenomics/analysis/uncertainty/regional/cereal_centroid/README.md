# Conditional cereal-cover centroid bounds

A cell contributes cereal-covered area `land_area × cereal_fraction`. On a
fixed geographic cell support, the modeled centroid is the area-weighted mean
of cereal locations, with coordinates in a declared projected metre system.
Cover means the fraction of **terrestrial area** occupied by modeled cereal,
not the fraction of the entire raster cell. An absent cell or cover is unknown,
not zero. A known sea cell may have terrestrial area zero. Every scenario must
have strictly positive cereal area in each period; otherwise no centroid is
reported for the family.

The caller supplies whole paired scenarios, each with a single chronology,
calibration and geometry identity. Coastal areas, cover, and period pairing
remain within the same scenario. The code enumerates the declared finite
family; it does not synthesize new combinations of marginal values. Within
each cell, a rectangle bounds the possible mean location of cereal-covered
land, measured relative to the cell coordinate. Nonnegative area weights
therefore yield a rectangular outer enclosure for each centroid. The bounds
may include points that no physical field attains. Their periodwise union can
lose correlations and has no single associated cereal total.

For two centroid rectangles, coordinate gaps yield a conservative minimum
squared distance; coordinate extrema yield a conservative maximum. They are
computed within each paired scenario before taking the global minimum and
maximum. These are outer bounds; zero lower bound does not prove a no-movement
witness. A positive lower bound certifies positive separation only for the
declared family and location rectangles. Equal rectangle extrema of width zero
identify an attained point when the represented state is feasible. The caller
must independently establish positive lower and upper multiplicative bounds on
physical distance divided by projected Euclidean distance on the relevant
support. The reported **squared metre** bounds include their squares. For real
CRS identifiers, the projection must resolve to a projected system with two
metre axes; the two explicitly named synthetic grids are separate fixtures.
The supplied distortion factors and validity over the support remain caller
assumptions. Geographic degrees and projected feet are refused.

The hand-checked tests use an invented planar metre grid, not Sweden:

| Scenario | Before covered area; centroid | After covered area; centroid | Squared displacement |
| --- | --- | --- | --- |
| Equal area, shifted | 1 m²; (0, 0) m | 1 m²; (10, 0) m | 100 m² |
| Different areas, no shift | 1 m²; (0, 0) m | 2 m²; (0, 0) m | 0 m² |

A separate control admits different coastal land areas within the same fixed
cell support and checks subcell rectangles, distortion, and exact rational
bounds. The rectangles and units are modeling assumptions in these controls.
They do not establish observed movement or uncertainty in a real landscape.
The centroid summarizes represented vegetation and does not establish the
migration of people, crops or fields.

## Missing Swedish inputs

A Swedish application requires an accessible, licensed common spatial support;
source-qualified terrestrial areas, masks and cover semantics for both periods;
a metric CRS and independently defensible distance-distortion bounds; and
joint chronology, PPE and cover scenarios. Subcell cereal-location limits and
coastal uncertainty must be represented rather than replaced with cell centers.
None are supplied by this synthetic calculation. It therefore produces no
Swedish map, national centroid, historical displacement, or publication figure.
Coordinate source and aggregation with #2570, #2835, #2853 and #2873.
