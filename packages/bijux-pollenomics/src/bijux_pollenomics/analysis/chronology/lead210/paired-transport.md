# Synthetic paired-tracer transport

Consider two equal-mass sediment compartments, a surface compartment `U_k`
and a deeper compartment `V_k` for each radionuclide `k`. Let `r > 0` be
constant downward accumulation turnover, `b ≥ 0` a symmetric two-way mixing
exchange, `λ_k > 0` a radionuclide decay constant and `S_k > 0` its boundary
supply to the surface. All rates have units year⁻¹; `U_k` and `V_k` are
activities per equal compartment mass and `S_k` is activity per mass per year.
The linear steady balances are

```text
0 = S_k - (r + b + λ_k) U_k + b V_k
0 = (r + b) U_k - (r + b + λ_k) V_k
```

Thus `b` transfers activity in both directions, `r` transfers activity down
and out of the deeper compartment, and decay operates in both compartments.
With `q = r + b`, positive source and decay give positive activities. For the
finite design observing one deep activity for each tracer with known sources,
solving the balances gives the exact inverse response
`h_k = S_k / V_k = r + 2λ_k + λ_k²/q`.

The Jacobian determinant of `(h₁,h₂)` with respect to `(r,b)` is
`(λ₁² - λ₂²)/q²`. It vanishes for equal positive decay constants and is
nonzero for distinct constants. The inverse-response transform is one-to-one
for positive activities. The rank condition is local; in this declared model,
the difference of the two `h_k` values separately determines `q`, after which
one response determines `r` and hence `b`. This establishes global
identification only within this idealized common-transport, known-source model,
not for general sediment systems.

| Accumulation `r` | Two-way exchange `b` | Decays λ₁, λ₂ | Inverse responses h₁, h₂ |
| --- | --- | --- | --- |
| 1 | 1 | 1, 1 | 7/2, 7/2 |
| 1/2 | 1/2 | 1, 1 | 7/2, 7/2 |
| 1 | 1 | 1, 2 | 7/2, 7 |
| 1/2 | 1/2 | 1, 2 | 7/2, 17/2 |

The first two settings yield identical deep activities when boundary sources
match, despite different accumulation and exchange. A missing second tracer
leaves this ambiguity. The second distinct decay separates the stated settings.
If each source is unknown, each candidate parameter setting can be paired with
positive source values to reproduce the two observations. If exchange differs
between tracers, `(r,b₁,b₂) = (1/2,1/2,11/10)` reproduces both responses of
the common-exchange setting `(r,b₁,b₂) = (1,1,1)` for decay constants 1 and 2.
Neither observation fit establishes that the tracers share transport.

The unknown-source ambiguity can also preserve the complete represented
two-compartment profiles rather than just their deep observations. Set
`U₁ = U₂ = 1`, `λ₁ = 1`, `λ₂ = 2`, and `q = r+b = 2`; the deep balances give
`V₁ = 2/3` and `V₂ = 1/2`. For `(r,b) = (1,1)`, the corresponding positive
sources are `(7/3,7/2)`. For `(r,b) = (1/2,3/2)`, they are `(2,13/4)`.
Both pairs of source and transport settings satisfy both compartment balances
and produce exactly the same four activities. More generally, changing `r` by
`ε` and `b` by `-ε` keeps `q` and both profiles fixed if each unknown source
changes by `εV_k`, provided all parameters and sources stay admissible. This
is a nonzero null direction of the sensitivity with source fluxes treated as
nuisance parameters. Known sources would disallow this particular change.

These rational controls are synthetic; they are not a paired Swedish sediment
record or a claim of source access. Real use requires co-located activity
profiles, units, background subtraction, sampling support, source and
measurement uncertainty, and independent evidence that the tracers share the
transport process. This two-box model represents symmetric exchange, not a
spatially resolved diffusion model.
