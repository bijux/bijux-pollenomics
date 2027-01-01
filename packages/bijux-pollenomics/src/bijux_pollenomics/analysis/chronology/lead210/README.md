# Finite lead-210 change-detection controls

This is a synthetic design for unsupported lead-210 activity, not a source
admission or an estimate of sediment accumulation. For nonnegative mass depth
`x`, the null mean of log activity is `a + b*x`; an alternative is
`a + b*x + delta*max(0, x - tau)`. The latter is continuous at the declared
breakpoint `tau` and has slope change `delta`. Each input axis is a finite,
explicitly enumerated set of exact rational values, not an interval or a claim
about its unenumerated interior. The full Cartesian product of the selected
intercepts, slopes, nonzero changes and breakpoints is compared on one shared
ordered sampling grid. Breakpoints beyond the sampled depth are allowed.

For common known variance `sigma² > 0`, observations are independent Gaussian
log activities with means given by one candidate and covariance `sigma² I`.
This Gaussian law is stipulated for the synthetic design; it has not been
validated as a measurement-error law for a retained activity profile.
For each pair the squared standardized mean distance is
`d² = sum_i (mu0_i - mu1_i)² / sigma²`. The calculation finds its exact minimum
across all declared pairs. For a pair of these Gaussian laws, the
Kullback–Leibler divergence is `d²/2`, so Pinsker's inequality bounds total
variation by `sqrt(d²/4)`. The larger of the worst-case false-positive and
false-negative probabilities is at least the average error for the closest
pair. The two-point bound therefore gives a minimax error lower bound
`max(0, (1 - sqrt(d²/4))/2)`. The square
root is rounded upward using exact integer arithmetic, so the reported rational
floor cannot exceed that analytical bound. A zero bound is uninformative; it is
not evidence that a test achieves zero error or that a particular estimator is
optimal. The bound applies only to the stated finite design, common variance and
independence assumptions.

When variance is exactly zero, the measurement laws are deterministic: any
shared mean vector implies a worst-case error of at least one half; finite
nonoverlapping mean sets can be distinguished without error in that idealized
model. Unknown variance yields no distributional or error bound. Real profiles
also need authenticated activity and background measurements, mass-depth units,
error covariance, supported measurement range, laboratory and source provenance,
permissions and scientific model review. No qualified lead-210 dataset or
maintained lead-210 activity consumer was identified for this control. Variable
supply, mixing and other sediment processes remain alternative explanations for
a changed activity slope.
