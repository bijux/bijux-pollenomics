# Conditional one-dimensional boundary envelopes

Let `g(x,θ)` be continuously differentiable on a compact rectangle
`[L,U]×[A,B]`, with `∂g/∂x≥m>0` and `|∂g/∂θ|≤K` throughout. If
`g(L,θ)≤0≤g(U,θ)` for every admitted `θ`, there is exactly one root
`x(θ)∈[L,U]`. For two parameters, subtract the two zero equations and apply
the mean value theorem in each variable: `|x(θ₁)-x(θ₂)|≤(K/m)|θ₁-θ₂|`.
The Hausdorff distance between the **complete singleton zero sets** equals
this distance. The conclusion is global only on the stated rectangle; local
normal displacement in a higher-dimensional region does not automatically
establish existence, component correspondence or a complete-set Hausdorff
bound.

The executable synthetic family `g=sx-θ`, `s>0`, verifies the existence
condition for every parameter and returns the exact rational envelope
`[A/s,B/s]`. For `s=1`, spatial domain `[-1,1]` and parameters `[-1/2,1/2]`,
the attainable boundary envelope is `[-1/2,1/2]`; the two extreme singleton
sets are distance 1 apart. The plot can be regenerated from the repository
root with:

```sh
mkdir -p artifacts
PYTHONPATH=packages/bijux-pollenomics/src python -m bijux_pollenomics.analysis.ecology.boundary_envelope > artifacts/boundary-envelope.svg
```

The assumptions matter. For `g=x³-θ`, a root moves from 0 to `1/n` when
`θ` moves by `1/n³`: no uniform linear displacement constant exists near the
zero gradient. For `g=x²-θ` on `[-1,1]`, `θ=1/4` has two roots, `θ=0` has
one, and negative `θ` has none. The affine checker refuses missing roots and
zero slopes instead of applying its bound to these other families. Actual
Swedish boundary locations require a source-qualified vegetation response,
parameter family, spatial domain and evidence of the gradient assumptions;
this synthetic zero set is not a historical observation.
