# Whole-vector normal PPE rejection

`rnorm_reveals` draws a vector from NumPy's coordinatewise normal generator
and repeats the whole draw until every represented value is nonnegative. It
returns the first accepted vector and raises after the declared attempt limit.
It takes marginal means and standard deviations, not a covariance matrix.
The bundled `LOVEexampleParams` PPE table is one supported input; this account
does not authenticate its historical source or claim a particular ecological
PPE distribution. The following probability statements describe an ideal model,
not an exact law for a finite pseudorandom stream or binary64 arithmetic.

The [English shared-PPE sensitivity account](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/english-lra-pollen-prediction.md#conditional-shared-ppe-sensitivity)
uses `fit_shared_ppe_likelihood`, which calls this sampler for each stochastic
vector and then requires strictly positive represented PPE. Its first vector
is a fixed nominal anchor, not a sample from the conditional law. Its retained
summaries describe that declared experiment; this derivation does not establish
the supplied moments, field covariance or confidence coverage.

## Joint law and attempt budget

Let independent, identically distributed proposal vectors `X_1, X_2, ...` have
joint law `P`, let `A` be the event that all coordinates are nonnegative, and
let `q = P(A)`. For any measurable set `B` and attempt `t`, independence gives

`P(T = t, X_t in B) = (1 - q)^(t - 1) P(X in B intersect A)`.

For a positive finite budget `K`, summing the disjoint attempts gives failure
probability `(1 - q)^K` and, when `q > 0`, the returned vector conditional on
success has law `P(X in B | A)`. If `q = 0`, all attempts fail; if `q = 1`, the
first attempt succeeds. These formulas require independent proposals with the
same joint law. Independence of *coordinates* is not needed for the geometric
attempt calculation, but is needed to replace `q` by a product of marginal
acceptance probabilities.

For independent normal coordinates with means `mu_i` and positive standard
deviations `sigma_i`, `q = product_i Phi(mu_i / sigma_i)`. A zero-standard-
deviation coordinate is a point mass: it contributes one when its mean is
nonnegative and zero otherwise. The implementation refuses the negative-mean,
zero-standard-deviation case before drawing, rather than exhausting the budget.
For comparison, an ideal standardized
bivariate normal with correlation `rho` has `q = 1/4 + asin(rho)/(2*pi)`;
when `rho = 1/2`, this is `1/3`, not the product `1/4`. This correlated law is
a hypothetical comparison and is not an option accepted by `rnorm_reveals`.
For its derivation, write the two variables as projections of an isotropic
standard Gaussian onto unit vectors separated by `acos(rho)`. Its angle is
uniform, and the intersection of the two nonnegative half-planes has angle
`pi - acos(rho)`.

## Accepted versus proposed moments

For one independent normal coordinate with positive `sigma`, put
`alpha = mu / sigma` and `lambda = phi(alpha) / Phi(alpha)`. Conditioning on
a nonnegative proposal gives accepted mean `mu + sigma * lambda` and variance
`sigma^2 * (1 - alpha * lambda - lambda^2)`. These follow by integrating the
standard normal density on `[-alpha, infinity)` and using its derivative
`-z*phi(z)`. The acceptance event factorizes across independent coordinates,
so these marginal formulas also apply to the accepted vector. A correlated
proposal generally does not factorize, and these coordinate formulas cannot
be transferred without its conditional joint law. Proposed means and standard
deviations must not be presented as accepted moments.

An ideal nondegenerate accepted normal is positive almost surely, but the code
accepts represented zero. A deterministic zero-standard-deviation, zero-mean
coordinate produces zero, and finite arithmetic can round a positive-scale
proposal to zero. Finite input parameters can also overflow to positive
infinity, which satisfies the sampler's nonnegative comparison. The downstream
LOVE analytical consumer requires finite, strictly positive PPE and refuses
both values. The distinction does not establish a
retained scientific error or select an empirical distribution.
