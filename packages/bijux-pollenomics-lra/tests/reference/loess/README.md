# Local-quadratic neighborhood contract

`Loess1D.fit` and prediction queries refuse masked values before conversion. All-false masks
retain the ordinary array behavior. At every split vertex a quadratic requires
three positive tricube weights and rank three under the existing equilibrated
SVD solve with relative cutoff `100 * binary64 epsilon`. Unsupported fits raise
`ValidationError`; the fitter does not change span or choose a lower degree.

The ten-point constant control with span 0.3 selects three neighbors, with the
farthest receiving zero weight. Native R 4.6.2 returns a constant but warns about
insufficient support, a pseudoinverse and near singularities. Its default span
0.015 errors. The maintained fitter refuses both cases. This is an explicit
compatibility limit, not a claim that R's warning-bearing result validates an
alternative fit. Span 0.5 constant/linear and four-point span 1 quadratic cases
are compared at edges and interior points by the live controls.

Run the native observation with an explicitly available `Rscript`:

```bash
python -m pytest -s tests/reference/loess/test_native.py
```

The wrapper preserves version, warnings, errors and predictions in its output.
It uses `stats::loess` directly, not an installed DISQOVER package. The recorded
local R executable and package-byte pins identify that observation; they do not
establish a source-built R installation. The existing source-locked R
certification remains a separate claim.

The GPM and `1overd` cases measure existing differences rather than certify full
translation equivalence. On the R 4.6.2 local observation, GPM at zero differed
by approximately `3.47e-10`; `1overd` also reported a kd-tree capacity warning.
The mask/rank guards leave both maintained kernels' admitted vertices, values
and derivatives unchanged in the before/after control. The adopted 45 stored
LSM curves retain their separate evaluation/refit tests and provenance limits.

No physical survival-function, spline-tail, reconstruction-accuracy or
historical-study conclusion is established by these controls. Those spline
support questions remain outside the masked/singular-neighborhood contract.
