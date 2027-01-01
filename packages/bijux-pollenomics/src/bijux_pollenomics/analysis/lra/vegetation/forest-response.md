# Forest pollen and productivity across periods

For forest cover c∈[0,1] and forest/nonforest productivity ratio r>0, the
forest pollen share is p=cr/(cr+1−c). Its denominator is positive. Positive
common scaling of both productivity components leaves r and p unchanged;
preservation is held equal across taxa in this example and is not absorbed
into a claim about productivity. In the interior, changing c to c′ and
r to r′=r [c/(1−c)]/[c′/(1−c′)] preserves p. At the boundary p=0 implies
c=0 and p=1 implies c=1 under finite positive r; zero productivity requires
a different model and is refused.

For paired observed pollen shares `(1/3,2/3)`, the following synthetic joint
states `(c₁,r₁;c₂,r₂)` all match the observations: `(3/4,1/6;1/4,6)` gives
forest change −1/2, `(1/2,1/2;1/2,2)` gives zero change, and
`(1/3,1;2/3,1)` gives +1/3. Exact enumeration of this declared family gives
attained bounds [−1/2,1/3]; its witnesses must not be combined as independent
marginals. If r is independently known to be fixed and positive across periods,
p is strictly increasing in c and the observed increase forces forest increase.
A fixed-r control identifies the sign, not the magnitude without a known ratio.

| Synthetic site | Joint state | Forest change |
| --- | --- | --- |
| A | Falling | −1/2 |
| A | Constant | 0 |
| A | Fixed productivity | +1/3 |

The rows are alternative states for one synthetic site, not three independent
sites. The [comparison figure](forest-response.svg) can be regenerated with
`python -m bijux_pollenomics.analysis.lra.vegetation.forest_response` using this
package on PYTHONPATH. Real Swedish interpretation needs matched chronology,
taxon definitions, independent productivity and preservation support; no
forest area is inferred here. See #2174, #2628 and #2664.
