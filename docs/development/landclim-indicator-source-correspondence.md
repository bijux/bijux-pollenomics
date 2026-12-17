# LandClim indicator source correspondence

The agricultural-indicator workflow compares each consumed cell's represented
means, standard errors, coordinates and quality against the retained published
inventory and its predecessor receipt before aggregating components. It also
checks that the selected source grid/window cohort matches the study input.
Thus matching the sum of cereal components alone cannot qualify a changed
component. The existing comparison uses represented floating-point values; it
does not prove source-token identity or scientific correctness.

New results record the predecessor receipt with the other consumed input
hashes and update the source-guard description; this adds a pin to the existing
result schema. Consumers that assume an exact input-pin roster must account for
that addition. The workflow checks those paths again after calculation. These before-and-after
checks detect differing reads but are not an atomic filesystem snapshot and
cannot rule out a change followed by restoration. They do not grant additional
source-use rights. An unchanged retained replay preserves the 2,250-row baseline
support, including its existing zero and missing-data behavior. No historical
report product is rewritten by this check.
