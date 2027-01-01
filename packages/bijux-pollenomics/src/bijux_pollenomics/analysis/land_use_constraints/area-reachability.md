# Area trajectories under bounded changes

For a finite ordered time axis, each agricultural-area fraction lies in a
declared closed interval inside `[0,1]`. A nonnegative rational limit `dᵢ`
restricts consecutive changes by `|Aᵢ₊₁−Aᵢ| ≤ dᵢ`. Forward propagation
intersects each observation with the previous reachable interval expanded by
its limit. Backward propagation intersects each forward range with the next
range expanded by the same limit. In one dimension both expansions are exact
intervals: concatenating a feasible prefix and suffix through any retained
value gives a joint trajectory. Thus the returned ranges are sharp pointwise
projections of a nonempty joint set. The accompanying constructor chooses a
compatible value at each adjacent time and witnesses either endpoint.

For fixed endpoints 0 and 1 with two limits of 3/4, the intermediate interval
is exactly `[1/4,3/4]`, and both endpoints have explicit complete paths.
Fixed endpoints 0 and 1 with one limit 1/2 are incompatible. Incompatibility
is reported rather than interpreted as an empty-but-successful bound. These
rate limits and observed intervals are assumptions; a pollen observation does
not establish agricultural area, and this one-dimensional model does not
establish a joint multi-category transition flow or a Swedish historical rate.
