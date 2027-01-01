# Identifiable and stable linear receiver targets

Let `K:H→Y` be a bounded linear operator between real Hilbert spaces. Let
`T⊂H` be a closed direction subspace, and suppose the baseline `v₀` and
`Kv₀` are known. An admissible signed field is `v₀+t`, `t∈T`; its target is
`q(v)=⟨h,v⟩`. With `A=K|T` and `h_T=Π_T h`, two admissible fields have the
same observation exactly when their difference lies in `ker A`. Their target
is the same for every such pair exactly when `h_T⊥ker A`, equivalently
`h_T∈closure(ran A*)`. This statement is for the entire affine direction
space; bounds and nonnegative vegetation can change its feasible differences.

A bounded linear observation estimator for the target exists exactly when
`h_T∈ran A*`. In one direction, if `h_T=A*w`, the estimator is the known
baseline target plus `⟨w,Kv−Kv₀⟩`. Conversely, every bounded linear
observation functional has a Riesz representative `w∈Y`, so equality on
all `t∈T` requires `A*w=h_T`. Range and closure need not agree. Identifying
a functional on exact data therefore does not always give a stable bounded
linear estimator. The baseline correction cannot be omitted when `v₀` is
not zero.

For a concrete infinite-dimensional example, let `H=Y=ℓ²`,
`(Kv)ₙ=vₙ/n`, `n≥1`. Finite-rank truncations converge in operator norm to
`K`, so it is compact and injective; applying the inverse to `(1/n)eₙ`
shows its norm is unbounded. The target `hₙ=1/n²` is stable because
`wₙ=1/n∈ℓ²` and `K*w=h`. The target `hₙ=1/n` belongs to `ℓ²` and is
identified because the kernel is zero, but `K*w=h` would require
`wₙ=1`, which is not in `ℓ²`; it has no bounded linear observation
estimator. Conversely, with `K=diag(1,0)` on `R²`, the fields `(0,1)`
and `(0,−1)` have equal observations and different targets for `h=(0,1)`.
These are analytic controls, not estimates of a pollen transport spectrum.

## A finite receiver network

Let an unknown signed field satisfy `||v||≤R`, `R≥0`, and let its exact
receiver observations be its inner products with finitely many named kernel
vectors `kᵢ`. Write `S=span{kᵢ}` and `h=h_S+h_perp`. The projection
estimator `⟨h_S,v⟩` is determined by the observations and has absolute
error at most `R||h_perp||`. At the zero observation, the admissible fields
`±R h_perp/||h_perp||` when `h_perp≠0` produce targets
`±R||h_perp||`, so every estimator has worst-case absolute error at least
that value. Hence the **global** minimax error is exactly
`R||h−Π_S h||`. This is a signed-ball result; with fixed nonzero observations
the remaining radius may be smaller, and nonnegative physical-cover
constraints can narrow the feasible fiber. At `R=0` or `h∈S` the error is
zero.

The executable control uses orthonormal coordinate receivers `e₁,e₂`, target
`h=e₁+e₃`, and `R=1`. The exact squared minimax error is 1; fields `±e₃`
attain the bound with the same zero observations. The code returns the exact
squared error for this explicitly finite coordinate model, not an assumed
Swedish network uncertainty. An empty observed-axis set is an admissible
zero-receiver design; repeated or nonexistent axes and negative radius are
refused.

A source-qualified national area weight, kernel family, coordinate units,
physical domain and actual observation model remain unavailable here. A lake
count alone does not establish that a national target is in a receiver span.
See #2536, #2603 and #2736.
