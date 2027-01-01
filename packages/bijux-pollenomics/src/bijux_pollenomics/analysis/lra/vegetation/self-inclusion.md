# Target self-inclusion in a regional mean

Consider a synthetic background equal to the mean of n≥2 independent
identically distributed observations Xᵢ with common mean μ and finite
variance σ²; X₁ is the local target. Including the target changes a leave-one-out
background B₋₁ to `B=(1−1/n)B₋₁+X₁/n`, so its exact self-inclusion influence
is `(X₁−B₋₁)/n`. In the iid model `Cov(X₁,B)=σ²/n`, while
`Cov(X₁,B₋₁)=0`. The expected squared in-sample residual is
`E[(X₁−B)²]=σ²(1−1/n)`, whereas the leave-one-out residual has expectation
`σ² n/(n−1)`. Using the fitted target in its own background can therefore make
this declared residual appear more accurate than an independently held-out
comparison. A shared unknown random regional mean or shared model error would
require additional covariance terms; physical exclusion alone does not prove
independence.

`binary_residual_losses` independently enumerates all 2ⁿ fair binary samples
for 2≤n≤12, computing exact loss and covariance values. For n=2 the reuse and
leave-one-out losses are 1/8 and 1/2, with covariances 1/8 and 0. Here σ²=1/4.
Using all records may still be appropriate for a clearly labeled descriptive
mean; these results concern an independence or predictive-validation claim.

This advances the target-self-inclusion question in #2150. Actual source
ancestry, alias and co-located-core exclusions, target-specific physical
identity and maintained regional/LOVE likelihoods remain to be qualified.
The synthetic comparison does not establish that a Swedish result was leaked.
