# Sampling and dependence in a finite cemetery model

This is a synthetic allele-indicator example; no ancient individual, cemetery,
kinship coefficient or population sampling frame is qualified. For a fixed frame
of `N` genetic indicators `X_i`, let `I_i` denote inclusion with known
`π_i=P(I_i=1)>0` and pairwise inclusion `π_ij`; let `I` be independent of the
joint genetic vector. For declared weights `w_i` summing to one, the
Horvitz–Thompson estimator is `T=Σw_i I_i X_i/π_i`. Its expectation is
`Σw_i μ_i`. By total covariance its unconditional variance is

`Σ_ij w_i w_j [π_ij Cov(X_i,X_j)/(π_iπ_j) + (π_ij/(π_iπ_j)−1) μ_i μ_j]`,

with `π_ii=π_i`. The second term is the finite-frame sampling covariance of
the conditional genetic means; the first is the expected conditional genetic
covariance. Both joint inclusion and genetic covariance must be admissible;
independence of selection and genetic values is an assumption, not a
consequence of unequal sampling.

For an independently checkable bounded cluster family, let each of `m`
independent cemeteries have latent allele probability `P_j=1/2±a` with equal
probability, `0≤a≤1/4`. Given `P_j`, each of `n` sampled allele indicators is
independent Bernoulli. Thus marginal variance is `1/4`, within-cemetery
covariance is `τ²=a²∈[0,1/16]`, and the complete-sample mean has variance
`τ²/m+(1/4−τ²)/(mn)`. For `m=n=2`, the maximum variance in this family is
`5/64`; defining variance-equivalent information as `(1/4)/Var(T)` gives a
sharp lower bound `16/5`, attained at `a=1/4`. This is not a universal count
of independent people. A distinct two-unit independent family with
inclusion `(1,1/2)` has HT mean variance `1/4` at `μ=1/2`, rather than the
complete-sample `1/8`; zero inclusion has no defined HT weight and is refused.

For a regional contrast between two independently sampled periods with the
same cluster model, the variance of the difference is the sum of their two
period variances. With a fixed `m` per period, increasing `n` leaves the
positive limit `2τ²/m` when `τ²>0`; increasing the number of independent
cemeteries decreases that component. Shared clusters across periods require a
cross-period covariance and cannot use this sum without qualification.

Family structure and selection can be confounded: inclusion that depends on
latent `P_j` changes both the selected family composition and its apparent
allele frequencies, invalidating the independence assumption above. For equally
weighted clusters with `P_j∈{1/4,3/4}`, inclusion probabilities `1/4` and
`3/4` respectively give observed mean `5/8` although the frame mean is `1/2`.
Both inclusion probabilities are positive; positivity alone does not remove
selection bias. Unequal
cemetery inclusion, kinship, source rights and a representative historical
sampling frame need independent evidence before applying the bounds. Exact
rational controls check the stated family and unequal-inclusion example; they
do not disclose or infer restricted individual data. Coordinate with #2587 and
#2632.
