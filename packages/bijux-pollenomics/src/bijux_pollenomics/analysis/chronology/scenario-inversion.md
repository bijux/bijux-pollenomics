# Chronology averaging and inversion

Let `s` index complete sample-to-window assignments, with declared weights
`w_s ≥ 0` summing to one. For the same source owner, taxon axis and target
window, first pool the counts assigned in each realization and divide by
that realization's positive count total to obtain `p_s`. Two distinct
estimands are `G(Σ_s w_s p_s)` and `Σ_s w_s G(p_s)` for reconstruction
map `G`. The executable comparison retains each state, its actual denominator,
input and output. A missing target or refused inverse reports its probability
mass and withholds both summary estimands; it does not silently condition on
surviving states. A supplied finite law does not establish a chronological
posterior or the feasibility of a source age model.

For an affine map `G(p)=Ap+b`, the two expressions agree whenever every
`p_s` and the weighted mean are in its admitted convex support. The Lean
theorem `Pollenomics.FiniteAffinePooling.weighted_affine` proves the scalar
finite weighted identity in integer units; scaling rational inputs and weights
to common denominators gives the exact finite rational statement, and applying
it componentwise gives an affine vector map. The Python control independently
tests that special case. The theorem concerns exact represented arithmetic,
not binary64 rounding or the LOVE numerical solver. For `G(x)=x²`, two
equally weighted states `0,1` give `G(E[x])=1/4` and `E[G(x)]=1/2`.
No derivative, second-order approximation or general curvature bound is
claimed.

`bijux_pollenomics_dev.source_completion.pollen_reconstruction.temporal_pooling.chronology_scenarios`
runs the maintained analytical LOVE operator on invented two-core observations
under two joint realizations, `a` or `b` in the same target window. Each
realization assigns both samples once: synthetic ages `(150,300)` and
`(300,150)` cal BP respectively use target `[100,225)` and adjacent
`[225,350)`; there is only one sample per synthetic core, so no unsupported
within-core depth reversal is implied. The declared equal weights are a
finite comparison, not a calibrated age law. Both states have 1,000 invented
pollen counts, a common two-taxon axis and the same invented site, regional
background, parameters and two ring geometries. The LOVE entrypoint source
SHA-256, assignments, age labels, count vectors and all output axes are
included in the generated JSON. The mean-of-inversions and inversion-of-mean
are actual separate LOVE calls; the printed differences are floating-point
model outputs, not formal numerical enclosures. Synthetic ages select the
window outside LOVE; each solver call receives the same placeholder age label
`1.0`, not an observed or fitted age.

One checked execution produced respective synthetic herb values `0.6894391615`
and `0.6529756331` in the first ring, with a maximum absolute component
difference of approximately `0.03646` across the two rings. These synthetic
values are not Swedish vegetation estimates or evidence that any historical
result is wrong. Qualified core identity, age assignments, taxon mapping,
regional support, physical model and source permissions would be needed for
an empirical analysis. Reproduce the finite synthetic report using:

```sh
python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.temporal_pooling.chronology_scenarios
```

The maintained `bijux-pollenomics-lra` implementation and its source licence
are described in that package's `NOTICE`; the numerical inputs in this example
are invented and do not transcribe the upstream example datasets.

This chronology comparison is separate from the within-window question in
[#2173](https://github.com/bijux/bijux-pollenomics/issues/2173): there, one
chronology assigns both sample groups to different subwindows, and the choice
is between inverting their pooled counts and averaging subwindow inversions.
If an affine inverse is evaluated on the same proportions with the same
weights, equality follows from the same finite identity. Different count-effort
and duration weights are different estimands even for affine maps. The existing
[#2345](https://github.com/bijux/bijux-pollenomics/pull/2345) consumer gives
both constant and changing synthetic LOVE controls with stated effort and
duration weights and records its actual-source eligibility limitations; its
private source-based derivatives are not public reuse authorization. The
existing artifacts demonstrate those controls but do not state the general
affine identity proved above.
Nonlinearity alone does not imply that every observation gives a difference.
The synthetic window assignments are declared directly; real joint assignment
feasibility remains with [#2117](https://github.com/bijux/bijux-pollenomics/issues/2117)
and common uncertainty propagation with [#2134](https://github.com/bijux/bijux-pollenomics/issues/2134).
