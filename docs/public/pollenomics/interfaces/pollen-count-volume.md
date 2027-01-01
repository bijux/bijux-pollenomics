---
title: Sample volume and pollen-count variability
audience: reader
type: guide
status: canonical
owner: bijux-pollenomics-docs
last_reviewed: 2027-01-01
---

# Sample volume and pollen-count variability

For a declared model in which `N | V` is Poisson with mean `lambda * V`,
`lambda` is a nonnegative intensity per unit volume and `V` is a nonnegative
volume. If the volume distribution has finite second moment, total expectation
and total variance give

```text
E[N] = lambda E[V]
Var(N) = lambda E[V] + lambda² Var(V).
```

The first term is the mean conditional count variance. The second is the
between-volume contribution. A variance larger than the mean therefore does
not by itself establish biological clustering.

The implementation `volume_mixture` evaluates these moments exactly for a
finite rational volume law. For synthetic intensity 2 and fixed volume 2,
the count mean and variance are both 4. If volume is 1 or 3 with equal
probability, the volume mean is 2, its variance is 1, and the count mean and
variance are 4 and 8. An independent control combines the conditional second
moments rather than using the total-variance expression.

A replicate design can identify the common intensity from `E[N] / E[V]` when
volumes are measured on a qualified scale, `E[V] > 0`, and the conditional
model and measurement assumptions hold. Measured replicate volumes can also
estimate their own distribution or variability; finite-sample estimation error
still needs separate treatment. If volume is unobserved, intensity 1 at fixed
volume 2 and intensity 2 at fixed volume 1 both yield exactly Poisson(2)
counts. Their count distribution alone cannot distinguish those inputs.

Shared preparation can correlate replicates; uncertain volume measurement
requires an error model or calibration; non-Poisson biological variation adds
another possible source of variation. None is modeled by this finite example,
and equal mean and variance do not identify a complete count law. No qualified
Swedish sample-volume dataset is asserted here. A source application requires
its measured-volume metadata, counting protocol, units, calibration and
independent review.
