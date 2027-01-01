# Synthetic preferential selection on a finite domain

Partition a bounded study region into cells of known positive areas `A_i`.
The covariate `g_i` is fixed within each cell. The latent vegetation state is
one of a finite set of fields `C_i = a + b g_i` taking values in `[0,1]`,
with a stated prior. Conditional on this state, the locations are a Poisson
point process with intensity `lambda_i = exp(alpha + beta C_i + gamma g_i)`.
The resulting unconditional process is Cox: its intensity is random through
the latent field. Conditional on the field, cell pollen successes are
independent binomial observations with stated trial counts and probability
`C_i`; this deliberately simple response is an assumption, not a fitted pollen
model. Cell counts and pollen are conditionally independent given the field.

For counts `n_i` and pollen successes `k_i` in `m_i` trials, the joint
likelihood conditional on a state is

`exp(-sum_i A_i lambda_i) product_i [(A_i lambda_i)^n_i / n_i!]`
`times product_i [choose(m_i,k_i) C_i^k_i (1-C_i)^(m_i-k_i)]`.

The exponential includes the point-process integral over the entire admitted
domain. The cell counts are the retained location observations; within-cell
locations carry no further information under the piecewise-constant model.
A cell with no sampled sites cannot contribute pollen trials; the checker
refuses that incompatible input. The state posterior sums this likelihood
against the specified prior. In the
comparison that ignores preferential selection, the pollen likelihood is
combined with the original prior: this is not generally the correct Cox
posterior conditional on the observed locations. The computation uses
floating-point logarithms and is not a certified numerical enclosure.

The observable log intensity is `(alpha + beta a) + (beta b + gamma) g`.
For any alternative admissible `a'`, `b'`, and `beta'`, setting
`alpha' = alpha + beta a - beta' a'` and
`gamma' = gamma + beta b - beta' b'` preserves it for every cell. For
example, `(a,b,alpha,beta,gamma)=(1/4,1/4,0,1,0)` and
`(1/2,0,-1/4,1,1/4)` give the same location intensity but different pollen
probabilities. An independent, qualified pollen response distinguishes these
fields in the synthetic experiment. Conversely, if `alpha`, `beta != 0`,
and `gamma` are independently known, intensity at two distinct `g` values
identifies `a` and `b`: nonzero preference alone does not prove ambiguity.

The construction is synthetic and does not establish either historical
sampling preferences or available-lake selection in Sweden. A usable Swedish
application requires an independently qualified domain, lake availability,
sampling history, covariates, response and independent pollen or sampling
constraints. Missing model classes cannot be resolved by the location map alone
(see #2632, #2669 and #2670).
