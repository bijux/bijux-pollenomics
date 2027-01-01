# Coupled regional and local correction ambiguity

For two taxa, let common vegetation cover be `(c,1-c)` with `0<c<1`, shared
positive relative productivity `ρ`, and positive regional and local correction
ratios `k_R,k_L`. For source `s`, the first normalized response is
`p_s=cρk_s/(cρk_s+1-c)`. This is a deliberately finite synthetic response,
not a claim that the maintained regional/local producer exposes these free
corrections. The denominator is positive by the stated interior domain.

The simultaneous transformation
`odds(c)'=h odds(c)`, `ρ'=jρ`, and `k'_s=k_s/(hj)` for positive `h,j`
preserves both outputs globally. Thus `(c,ρ,k_R,k_L)=(1/2,1,1,2)` and
`(2/3,1,1/2,1)` yield the same `(p_R,p_L)=(1/2,2/3)` despite different
vegetation. Scaling productivity and inversely scaling both corrections gives
another symmetry. Boundary cover and zero response ratios require a separate
model and are refused here rather than inferred from an interior derivation.

Using log odds and log ratios as coordinates, the two response equations have
Jacobian rows `(1,1,1,0)` and `(1,1,0,1)`; its rank is two and its two
independent null directions are `(1,0,-1,-1)` and `(0,1,-1,-1)`. Eliminating
both local freedoms needs at least two independent scalar constraints in this
four-parameter interior model. Knowing `ρ` and `k_R` supplies such constraints:
the regional odds recover `c`, and local odds then recover `k_L` exactly.
This rank statement is local and specific to the declared model; the explicit
symmetry is global. Different active constraints or normalized outputs need
separate analysis.

Actual producer correction parameters, common physical support and independent
PPE/transport calibrations must be established before applying this model.
Uniqueness of a fitted parameterization is not proof that corrections are
physically identified or that vegetation changed.

The response ambiguity relates to #2542, #2566 and #2664; their ecological
support and source-qualified calibration questions remain separate from this
synthetic structural result.
