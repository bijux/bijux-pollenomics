# Conditional signs in analytical LOVE

For fixed nonnegative counts and regional correction components, positive PPE,
and positive total adjusted pollen weight, write `w_i = count_i / PPE_i`,
`W = sum(w_i)`, `r_i` for the regional correction, and `R = sum(r_i)`.
The maintained analytical equation returns
`v_i = (w_i / W) * (1 + R) - r_i`. Consequently `v_i >= 0` exactly when
`w_i * (1 + R) >= W * r_i`. Summing the signed vector gives one; this does
not make a negative vector a composition. Equality is an admitted zero
component. This algebra describes the fixed inputs, not a constrained fit,
physical support, field accuracy or a universal model failure.

The accompanying check uses exact rational synthetic cases and compares them
with the actual analytical consumer. It separately reconciles the retained
31-taxon English fold and ring ledgers with their report and the later 30-taxon
ring dispositions with their distinct report. Those public records are
summaries: this check does not rerun the private numerical products or certify
the saved equation residuals. The two populations have different taxa and
requests and must not be pooled. No clipping, renormalization or inferred
prediction is introduced; a constrained optimizer is a different calculation.

Run from the repository root with the normal LRA test environment:

```sh
python -m pytest --import-mode=importlib \
  packages/bijux-pollenomics-lra/tests/reference/analytical_feasibility/test_signed_feasibility.py \
  packages/bijux-pollenomics-dev/tests/essd_reproduction/test_analytical_refusal_summaries.py
```
