# Site values and changing weights

For one declared complete common site set, let both period weights be
nonnegative and sum to one, and let x₀,x₁ be compatible site values. The exact
identity `Δ=Σw₀(x₁−x₀)+Σ(w₁−w₀)x₁` splits mean change into a value term
using earlier weights and a weight term using later values. This convention is
asymmetric: another reference convention assigns interaction differently.
Neither term identifies a causal mechanism.

With `x₀=(1/10,4/5)`, `x₁=(1/5,9/10)`, `w₀=(1/10,9/10)` and
`w₁=(9/10,1/10)`, both sites rise by 1/10, yet the aggregate changes from
73/100 to 27/100. The value term is +1/10 and weight term −14/25, summing
to −23/50. The weighting change alters the represented site population; it
does not establish a fixed-area national decrease. Fixed weights make the
weight term zero, and unchanged site values make the value term zero.

`decompose` retains site identities and exact rational values, refuses missing
or duplicate sites and unnormalized weights, and does not impute unobserved
support. This advances the specified support-reversal control in #2161. Actual
matched Swedish site definitions, independent basins and population weights
remain required for an empirical site or national summary.
