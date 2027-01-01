# Replicate information in a binary logistic-normal model

This is a synthetic design, not a fitted pollen data set. Let a biological
replicate have reference log-ratio Z distributed as N(0, v), and conditional
on Z let technical grains be independent Bernoulli draws with probability
p(Z) = 1/(1 + exp(-Z)). The second taxon has reference logit zero. Adding a
common constant to both logits changes neither probability; the reference
coordinate removes this softmax shift. Here the mean is known to be zero and
the scalar variance v is the only unknown parameter. The conclusions do not
establish identifiability for a general multivariate or unknown-mean model.

With no grains the count is deterministically zero. With one grain per
independent biological replicate, symmetry gives E[p(Z)] = 1/2 for every v.
Consequently the entire data distribution is the same for every v: more
independent one-grain replicates cannot identify it. This is a statement about
laws, not the outcome of one observed realization.

For two conditionally independent grains from the same biological replicate,
write q(v) = E[p(Z)^2]. The ordered outcome probabilities are
(q, 1/2 - q, 1/2 - q, q); the count probabilities are
(q, 1 - 2q, q). If X is standard normal,

    q(v) = 1/4 + E[tanh²(sqrt(v) X / 2)] / 4.

At v = 0, q = 1/4. For finite v > 0 the integrand is strictly increasing in v
for every X != 0. Dominated convergence therefore gives a continuous, strictly
increasing map from [0, infinity) onto [1/4, 1/2). Thus the complete pair law
identifies v globally in this model. Its scalar Fisher information is strictly
positive at each finite interior v > 0: q'(v) > 0 and all four outcome
probabilities are positive. At v = 0 the parameter is on the boundary; this
interior rank statement is not applied there. In contrast, two grains from
independent biological replicates have the uniform ordered law regardless of
v. Grouping the technical trials is essential.

The implementation evaluates the exact law given rational q and supplies a
numerical quadrature diagnostic for q. The quadrature is not an interval proof;
the identifiability result follows from the argument above. Unknown means,
multi-taxon covariance, sampling biases, sample provenance and qualified
biological/technical replicate metadata remain outside this example. A single
realization cannot recover the law without uncertainty, and no universal
minimum number of replicates is claimed.

The present source tree has no other logistic-normal implementation or
qualified consumer with documented independent lake or technical replicate
identities. The mixture-law variance question in #2568 and the regional
heterogeneity question in #2622 require their own model and source assessment;
this example does not establish either conclusion for observed pollen.
