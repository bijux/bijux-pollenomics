# Regional–observation covariance in a linearized contrast

Let observation and regional perturbations be jointly square-integrable
random variables y and r, with gradients gᵧ and gᵣ for a declared local
linearization. Its variance is
`gᵧ² Var(y) + 2 gᵧgᵣ Cov(y,r) + gᵣ² Var(r)`.
The covariance term appears twice because the two cross blocks are transposes.
This is an exact identity for the linearized quantity; it does not bound a
nonlinear Taylor remainder or establish a probability law.

With unit marginal variances and unit gradients, covariance +1/2 gives
variance 3 and covariance −1/2 gives variance 1. In both cases omitting the
cross terms reports 2. Both exact covariance matrices are positive definite;
the singular matrices with covariance ±1 are positive semidefinite and also
permitted. The checker rejects a negative marginal variance or a covariance
whose square exceeds the product of marginal variances. Gradients carry the
appropriate output/input units; all values in the controls are dimensionless.

This advances the cross-covariance obligation in #2134. A real regional/local
uncertainty result requires a source-qualified joint law, shared draw identity,
derivatives and nonlinear error control. A covariance interval alone is not a
confidence interval or evidence that these synthetic dependencies apply to
Swedish observations.
