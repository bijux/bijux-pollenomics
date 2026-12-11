# DISQOVER 0.9.14 source compatibility

This package separates **source-compatible behavior** from any later scientific
revision. Changes to the conventions below require a new algorithm identifier
and independent parity baseline.

## Dispersal

- LSM fall speeds are rounded using R-compatible decimal rounding before model
  selection.
- Serialized LSM models do not extrapolate outside their fitted domain.
- GPM and lake calculations retain the source package's diameter/radius calling
  conventions; they are not normalised behind the caller's back.
- `1overd` is retained because it is an active source option, although it is not
  interchangeable with a mechanistic dispersal model.

## REVEALS

- Cover is rounded to three decimals at the draw level before summaries.
- Summary order and sample standard deviation match the source wrapper:
  mean, median, 90th percentile, 10th percentile, sample SD.
- The Python API permits deterministic and supplied-draw execution for testing;
  these are explicit extensions, not claims about the R default RNG stream.
- Equation B1 preserves its ordinary finite arithmetic. When products or
  reciprocal weights exceed floating-point range, it normalizes the same
  nonnegative weights in log space before draw-level rounding; zero-count taxa
  retain zero cover. Independent common-scale and exact-ratio tests cover this
  numerical fallback. They do not certify the R runtime's overflow behavior or
  add scientific admissibility to an input.

## Analytical LOVE

- Rings are valid only where `inner > local_diameter / 2`, matching the source's
  strict inequality.
- Regional and local K arguments differ in the source and remain distinct.
- Low-level `lov` and `LOVEr` estimates are not clipped or renormalised after
  regional subtraction. Maintained analytical workflows default to the explicit
  [nonnegative cover assumption](love-cover.md), with raw diagnostics retained
  and a distinct algorithm/compatibility identity. Select
  `analytical_cover_policy='source-raw'` for literal source replay.
- The source spelling `OutlierQant` remains in the compatibility return object.

## Optimised LOVE

- `calK` forces the peatland deposition path because DISQOVER 0.9.14 marks the
  corresponding lake-ring path unresolved.
- The terrestrial/geometric area correction is retained.
- The source samples a local PPE vector but does not use it in the objective;
  Python compatibility preserves this rather than silently changing the model.
- The observed local pollen vector receives `+0.001` inside log distance without
  subsequent renormalisation.
- Cover is rounded to four decimals and modeled pollen percentages to two before
  wrapper summaries.

## Optimisers

SciPy differential evolution is a Python backend, not a reimplementation of
RcppDE/DEoptim. Compare model objectives on common candidates separately from
convergence behavior. `ReplayOptimizer` exists for that purpose.

A supplied optimizer must return a finite vector within the original box, a
finite objective, nonnegative iteration count, positive search evaluation count
and boolean success. The boundary owns the returned vector and independently
evaluates the deterministic objective on it before LOVE publishes reconstructed
cover, modeled pollen or objective summaries. The reported and evaluated values
must agree within `1e-12` absolute and relative tolerance. That tolerance is fixed
for this boundary and does not replace the declared R oracle tolerances.

The independent certification evaluation is reported as `certification_nfev=1`,
separate from the search evaluation count (`nfev`); replay keeps its candidate
count. A custom backend's reported search count must match the objective calls
observed by the adapter, whether or not a budget is set. A backend that performs
no search calls is not accepted. Native SciPy results use `certification_nfev=0`,
since their recorded best objective comes from the bounded search itself. Certification
preserves a backend's failure status and does not establish global optimality or
convergence parity. `tests/unit/optimization/test_solver.py` checks invalid
solutions, immutable original bounds, retained failure diagnostics and a complete
LOVE consumer with a symmetric known cover and forward pollen expectation.

`max_evaluations` limits search objective calls per ring and repeat. A custom
backend receives a guarded objective and cannot cause further objective
evaluations after that limit. A returned budgeted result must report the observed
search call count. Independent certification adds one evaluation beyond this
search limit, so the maximum numerical work is `max_evaluations + 1` objective
calls for a custom backend. This is an explicit bounded overhead, not a hidden
search evaluation. An exhausted custom search retains its best finite evaluated
candidate with failure status. If its completed iteration count is unavailable,
`nit=0` and the diagnostic message state that limitation.

Replay evaluates a bounded prefix when its candidate set exceeds the search
budget. It reports failure until every declared candidate has been evaluated,
even if the prefix already contains the global best candidate. The public LOVE
workflow refuses those incomplete results through `ConvergenceError`. A prefix
with no finite candidate is refused. Complete replay preserves its original
candidate count and makes no convergence claim.

Custom backends receive `tolerance` and `max_evaluations` when their signatures
accept those keywords. The original `rng`, `maxiter` and `popsize` calling
convention remains supported. Search budgets are enforced by the objective
boundary even for backends with that older signature. Tolerance retains each
backend's meaning; forwarding it does not establish equivalent stopping rules
between SciPy, R or another backend.
