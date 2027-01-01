# Conditional Dirichlet–multinomial count variation

For a single sampling unit, let the ordered vector `P` have a proper Dirichlet law with strictly positive shapes `αᵢ`, total `α₀`, and `pᵢ=αᵢ/α₀`; conditionally on `P`, let `N` be multinomial with fixed integer total `n`. The unit is a hypothetical independently sampled pollen count, and the source identity is the synthetic `Dirichlet(1,1)` two-taxon fixture. This does not establish the pollen sampling law or estimate overdispersion for a Swedish site.

By conditional expectation, `E Nᵢ = n pᵢ`. Conditional multinomial covariance and the Dirichlet covariance `Cov(Pᵢ,Pⱼ)=(pᵢ 1ᵢ₌ⱼ−pᵢpⱼ)/(α₀+1)` give, by total covariance,

`Cov(Nᵢ,Nⱼ) = n(n+α₀)/(1+α₀) (pᵢ 1ᵢ₌ⱼ−pᵢpⱼ)`.

Every row sums to zero because the total count is fixed. The variance inflation factor `(n+α₀)/(1+α₀)` tends to one as concentration tends to infinity at fixed `p`; it is exactly one at `n=1`, not generally at a finite concentration. Zero shapes are outside the proper Dirichlet contract; a zero-probability limiting component requires a separate model.

For `n=1`, the complete observation law is categorical with probabilities `p`, independent of `α₀`, so concentration is not identifiable from any number of independent units with one grain each. With independent units of a fixed `n≥2`, the joint count law identifies `p` from its mean and, provided at least two positive categories, identifies `α₀` from the probability that two exchangeable draws within a unit both belong to category i: `pᵢ(α₀pᵢ+1)/(α₀+1)`. This is a population-law statement, not a claim that a finite observed count identifies a parameter exactly.

The executable checker evaluates the exact Dirichlet–multinomial probability mass and covariance using rational arithmetic. Enumerating the three possible counts for `n=2` and `α=(1,1)` gives equal probabilities `1/3`, variance `2/3`, and covariance `−2/3`; the companion Lean propositions check those arithmetic controls, not the derivation of the probability law. Estimating a real concentration requires authenticated sample units, replicate counts and evidence for the common mixture and dependence assumptions. A sensitivity family is appropriate until that evidence is available. Coordinate interpretation with #1300 and #2134; neither conditional moments nor arithmetic controls establish ecological coverage.
