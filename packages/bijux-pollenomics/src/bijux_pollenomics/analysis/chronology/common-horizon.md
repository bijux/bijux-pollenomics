# Common horizon under bounded material offsets

For each material, represent its already admitted age support as a nonempty
finite union of closed rational intervals and an independently admitted closed
offset interval. Define measured age = common horizon age + material offset;
all values have the same declared scale and units. Under the explicit box
assumption that any age and offset in their respective intervals can occur
together, a branch `[a,b]` and offset `[c,d]` admit horizon ages `[a-d,b-c]`.
The checker forms the union for each material and intersects these unions
across materials. Endpoints are retained and disconnected branches are not
filled. This is exact for the declared independent support model, not for
correlated offsets or calibration errors; those need their joint feasible set.

For synthetic supports `[1,2] ∪ [5,6]` and `[2,5]` with zero offsets, the
common horizon set is `{2,5}`. A third support `[3,4]` is incompatible with
the first even though it intersects the convex hull `[1,6]`. An empty
intersection is conditional on the represented assumptions, not evidence of
a historical impossibility. Missing support is refused rather than treated as
an empty or infinite interval. A numerical union is not a posterior, and a
known material identity does not establish a common depositional horizon.

Source use requires independently qualified horizon identity, material and
offsets, calibrated age branches, scale, units and shared calibration
dependence. This synthetic calculation does not establish SEAD provider
semantics, infer a reservoir correction, or validate a radiocarbon calibration.
