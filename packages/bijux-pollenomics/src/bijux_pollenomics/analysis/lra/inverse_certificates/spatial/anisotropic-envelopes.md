# Point-observation envelopes under an anisotropic seminorm

This synthetic finite domain is not a Swedish reconstruction. Each cell has a
unique identity, declared Cartesian coordinate `(x,y)`, and nonnegative area
weight `w` with `Σw=1`. The modeled distance is
`d(p,q)=s|pₓ−qₓ|`, for `s≥0` in inverse coordinate units. It is the
seminorm `sqrt((p−q)ᵀQ(p−q))` with `Q=diag(s²,0)`, which is positive
semidefinite. This example is intentionally singular: points with the same
x-coordinate have distance zero, regardless of y. A field satisfying
`|C(p)−C(q)|≤d(p,q)` must assign those points the same value. This is a
strong directional invariance assumption, not unbounded variation in y.
Cover values lie in `[0,1]`.

Each source-owned point observation at cell `i` is an interval
`[lᵢ,uᵢ]⊂[0,1]`. On the complete finite frame define

`L(p)=max(0, maxᵢ(lᵢ−d(p,i)))` and
`U(p)=min(1, minᵢ(uᵢ+d(p,i)))`.

The constraints are compatible exactly when
`lᵢ−uⱼ≤d(i,j)` for every ordered observation pair. Necessity follows from
the triangle inequality; sufficiency follows because both displayed fields
are 1-Lipschitz in `d`, lie in `[0,1]`, and satisfy every interval under
those inequalities. Their pointwise order follows from the same inequalities
and the triangle inequality. Every admissible field lies between them, and
**each whole field** `L` and `U` is admissible, including zero-distance
classes. Therefore `ΣwL` and `ΣwU` are sharp weighted bounds, attained by
these same two fields; combining unrelated pointwise endpoints is not needed.

For three equally weighted cells with x-coordinates 0, 1 and 2, `s=1/2`,
and point observations `C(0)=1/4`, `C(2)=3/4`, the middle-cell envelope is
`[1/4,3/4]`. The attained area-weighted range is `[5/12,7/12]`. The
[synthetic support map](anisotropic-support.svg) distinguishes the two
point-constrained locations from the model-bounded middle cell. An uncertain
observation interval remains an interval; a zero-gradient model with one
point value yields one constant field. Conflicting values at the same
zero-distance class are refused. Missing observations or a missing gradient
assumption return unavailable, not an empirical extrapolation; invalid
weights and out-of-frame measurements are refused.

This construction accepts a particular rank-one PSD anisotropy; it does not
certify an arbitrary matrix or a continuous Swedish national mask. The input
is an independently qualified **point cover** interval, whereas an actual
lake pollen observation is an integrated response with transport, chronology
and taxon uncertainty. No transformation from that response to these point
constraints has been established. The physical metric, source support, area
weights and independently justified gradient remain missing for a Swedish
application; coordinate #2550, #2683 and #2670. These deterministic bounds
are not confidence coverage.
