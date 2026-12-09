# Nonnegative analytical LOVE cover

Analytical regional subtraction can produce signed local cover. The maintained
`run_love`, `run_love_from_regional_draws`, `run_lra` and `run_lra_series`
workflows default to the explicit modeling assumption `clip-and-renormalize`:

1. Replace each negative taxon cover with zero, retaining its taxon position.
2. Divide the remaining covers by their positive sum.
3. Multiply by 100 when presenting percentages.

For example, `[70, 35, -5]` becomes `[70/105, 35/105, 0]`, or approximately
`[66.6667, 33.3333, 0]` percent. `[80, 35, -10, -5]` becomes
`[80/115, 35/115, 0, 0]`, or approximately
`[69.5652, 30.4348, 0, 0]` percent. Surviving taxa retain their relative ratios.
Values above 100 are not capped before closure.

Apply the rule separately to each replicate and supported ring before computing
means, marginal quantiles and sample standard deviations. The mean composition
therefore totals one. Marginal quantiles and standard deviations are summaries
of those adjusted draws; they are not themselves compositions and are not
renormalized. Unsupported rings remain missing. A supported draw with no
surviving positive mass is explicitly marked as failed for that ring; its
complete taxon vector is omitted from all adjusted summaries for that ring.
Other rings can have different valid draw populations. A supported ring with no
valid draws, or any supported nonfinite draw, raises `LoveCoverDrawError`,
including per-draw statuses and zero-based empty-ring indices. This conservative
nonfinite refusal avoids publishing raw outlier diagnostics with misleading
missing-value counts. Failures earlier in the analytical equations also refuse
the whole run and are not part of this cover-policy accounting.

If a surviving positive component rounds to zero during closure, the run is
refused with `positive_love_cover_unresolved`. The error retains the attempted
draw statuses and identifies affected draws as `support_unresolved`; this keeps
numerical loss distinct from a zero produced by clipping. This conservative
refusal can also occur when a differently ordered exact calculation would round
to a representable positive value.

The assumption is a pragmatic interpretation of otherwise impossible cover,
not a new physical equation or evidence of ecological accuracy. It changes the
estimand and uncertainty summaries. Negative raw values still identify tension
between the observations, regional correction and assumed parameters; clipping
does not establish that the affected taxon was truly absent.

`LoveResult.cover` contains adjusted fractions. `auxiliary` retains
`raw_cover_mean`, `raw_cover_q10`, `raw_cover_q90` and `raw_cover_sd` without
clipping. Outlier counts and quantile diagnostics always describe the raw
equation. With `retain_samples=True`, `samples['cover']` contains adjusted draws
and `samples['raw_cover']` contains raw draws. The writer exports these through
the existing auxiliary tables and sample archive. Manifests identify
`analytical_cover_policy`, algorithm `LOVE-analytical-clip-and-renormalize` and
compatibility mode `analytical-love-clip-and-renormalize`; result contracts
identify the same assumption and diagnostic basis.

`auxiliary['cover_draw_status']` records the status of every draw and ring,
including unsupported rings; `auxiliary['cover_draw_accounting']` records each
ring's attempted, valid, nonfinite, zero-positive-mass and total failed counts.
Both tables are written even when samples are not retained. Manifests contain
the same per-ring totals and identify the per-ring conditioning population.
No cross-ring covariance or independent ecological coverage is implied by these
summaries. Sample SD is undefined when only one valid draw survives.

When conditioned draws are retained, `auxiliary['cover_draw_covariance']`
reports within-ring taxon-pair sample covariance in squared fractions, using
the same complete valid draws and the `n - 1` denominator. Unsupported rings
and rings with one valid draw have missing covariance. Cells whose nonzero
covariance is lost numerically, or whose exact-zero check exceeds its work
budget, are explicitly `numerically_unresolved` rather than reported as zero.
The result contract records the CSV and its limits. If the table would exceed
100,000 entries, the existing cover and draws remain available and the contract
records a resource-limit disposition instead. These covariances describe the
retained conditioned draws; they do not establish a joint ecological law.

For explicit historical source replay, set
`analytical_cover_policy='source-raw'` on `LoveConfig` or
`RegionalDrawLoveConfig`. The low-level `lov` and `LOVEr` functions always
retain source arithmetic and signed outputs. Source-compatible equations and
geometry do not imply literal source parity for adjusted cover. Historical
saved results keep the assumptions under which they were produced.

Optimized LOVE retains its existing nonnegative constrained estimator. This
cover assumption does not alter counts, PPE draws, kernels, variances, physical
source admission, historical sample identity or held-out validation criteria.

## Standalone input ownership

`run_love(..., input_ownership="snapshot")` copies supported local and regional
pollen, parameters, rings, configuration and supplied draw or replay arrays
before calculation. `run_love_from_regional_draws` accepts the same option;
it keeps the authenticated source's bytes-backed immutable tensor linked to its
source object rather than replacing it with a detached copy. The manifest names
the ownership mode and hashes the values actually captured. The default remains
borrowed. Capture is sequential, not atomic, so callers must keep all inputs
stable during copying. Unsupported objects, masks, DataFrame attrs and dtype
metadata are refused for snapshot mode. Source identity is not proof of source
custody or independent ecological validity.

Result bundle writers require an absent or empty destination and refuse an
existing nonempty directory or destination symlink before writing. Use a new
directory for each run so retained draws, failure accounting and manifests
cannot be mixed with a prior result. This preflight is not an atomic or
concurrent-writer guarantee; keep the destination stable while writing.
