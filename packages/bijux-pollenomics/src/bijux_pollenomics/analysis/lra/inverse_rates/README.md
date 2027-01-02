# A conditional inverse-rate contract

This mathematical control is synthetic. It does not establish a resolution,
noise distribution, or convergence rate for pollen reconstruction. The
maintained `bijux_pollenomics_lra/reconstruction/optimized.py` evaluates a
normalized, nonlinear LOVE pollen prediction with a log-Euclidean objective
and a box-constrained optimizer. Its implementation does not establish the
diagonal compact operator, observation experiment, or source ball below.
Connecting the two requires a qualified observation model, operator spectrum,
loss, admissible vegetation class, and evidence for the relevant constants.
The finite minimax question in #2593 and optimizer stability in #2565 concern
different contracts; neither implies this inverse rate or conversely.

## Compact diagonal experiment

Let `K` act on real square-summable sequences with `K e_j = j^(-p) e_j`,
where `p > 0` and `j >= 1`. Its finite-rank truncations converge in operator
norm because the remaining norm is `(N+1)^(-p)`, so `K` is compact. Let the
unknown obey `sum j^(2s) theta_j^2 <= R^2`, with `s,R > 0`. Observe
`y = K theta + e`, where the deterministic, possibly adversarial error obeys
`||e||_2 <= epsilon`; loss is `||estimate - theta||_2`. This is a bounded-error
experiment, not an independent Gaussian noise model.

For `0 < epsilon <= R`, put `q=(R/epsilon)^(1/(s+p))` and `N=ceil(q)`.
The spectral cutoff estimator has error at most `R N^(-s) + epsilon N^p`:
the terms are respectively the ellipsoid tail and amplified noise. Since
`q <= N <= 2q`, the bound is at most
`(1+2^p) R^(p/(s+p)) epsilon^(s/(s+p))`.

For the lower bound, take `theta+ = R N^(-s) e_N` and `theta- = -theta+`.
They lie in the ball and `||K theta+|| <= epsilon`; observation zero is
therefore compatible with either under admissible errors. For any estimate,
the triangle inequality makes one error at least `R N^(-s)`, which is at
least `2^(-s) R^(p/(s+p)) epsilon^(s/(s+p))`. Thus the upper and lower rates
match for this specific model. For example the exponent is `1/2` for `s=p=1`,
`1/3` for `s=1,p=2`, and `2/3` for `s=2,p=1`.

## Conditional sub-lake ambiguity

In a dimensionless periodic spatial coordinate, take normalized sine modes
`phi_j(x)=sqrt(2) sin(2 pi j x)` and the same diagonal smoothing experiment
with `s=p=R=1`. A fixed background of `1/2` plus or minus `a phi_N`, with
`a=1/N`, remains in `[0,1]` for `N>=3`; a complementary component can be
`1-f`. For `epsilon=1/16`, `N=4` and `a=1/4`, the two perturbations are
nonnegative and generate the same zero perturbed observation with opposite
errors of norm `1/16`. Their fine-scale L2 separation is `1/2`, forcing error
at least `1/4` for one of them. These are synthetic fields and a specified
spectral smoother, not a measured lake or an empirically established spatial
kernel. The two-point argument preserves the fixed background; the earlier
matching upper and lower rates concern the stated unrestricted ellipsoid.

## Tikhonov source condition

For a contraction `K`, `theta=(K* K)^nu w`, `||w||<=R`, and `0<nu<=1`,
Tikhonov estimation `(K* K + alpha I)^(-1) K* y` has bias at most
`R alpha^nu` and noise amplification at most `epsilon/(2 sqrt(alpha))`.
Indeed, for a spectral value `lambda`, `alpha lambda^nu/(lambda+alpha)`
is at most `alpha^nu`, while `sqrt(lambda)/(lambda+alpha)` is at most
`1/(2 sqrt(alpha))`. Choosing `alpha=(epsilon/(2R))^(2/(2nu+1))` gives
`2 R^(1/(2nu+1)) (epsilon/2)^(2nu/(2nu+1))` for positive epsilon. For
`nu>1`, qualification saturates: at `lambda=1`, the bias is
`alpha/(1+alpha)`, which is not `O(alpha^nu)`. With `nu>0` a source-condition
signal has zero nullspace component. The estimate also returns zero there;
an unrestricted nonzero nullspace component cannot be recovered.

`finite_tikhonov.py` provides exact rational finite-dimensional witnesses
for `nu=1/2` and `nu=1`. Its checker reconstructs the observation, estimate,
and squared error independently and checks the conservative squared bound
`2(R^2 alpha^(2nu) + epsilon^2/(4alpha))`. It does not verify the infinite
model assumptions for an empirical producer. Regression tests include null
modes, incompatible witnesses, and the positive two-point construction.
