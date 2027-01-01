# Local contrasts and target-excluded backgrounds

For a local result L calculated with target-excluded background B₋ and a
separately calculated full regional result B, on compatible target, period,
taxon, footprint, scenario and units, the exact identity is
`L−B = (L−B₋) + (B₋−B)`. The terms distinguish the local correction from the
change of regional donor design. `decompose` requires the local result's
background identity to match B₋ and refuses substitution of the full curve;
an unavailable excluded pool gives unavailable, not zero. Input identity is
necessary but is not evidence that support, taxonomy or source qualification
are scientifically valid. Signed local diagnostics are retained.

A synthetic control uses L=1/2, B₋=1/3 and B=1/4. The respective terms are
1/6, 1/12 and 1/4. This advances #2156; actual paired Swedish results,
source-qualified regional calculations, uncertainty and geographic support
remain necessary.
