# Residence distributions and taxon survival

Suppose a taxon has survival exp(-λt) at nonnegative rate λ and residence
time t. For two independently qualified, positive residence-time probability
laws, their expected survival ratio is L₁(λ)/L₂(λ), where Lᵢ is a Laplace
transform. For finite nonnegative λ, a probability law on finite times has a
strictly positive transform, so the denominator is nonzero. Identification on
a declared rate domain is exactly injectivity of this ratio on that domain.
This assumes a shared taxon decay rate and known fraction distributions; two
fractions alone do not establish either assumption.

If fraction 1 has residence time 1 and fraction 2 time 2 in common units,
the ratio is exp(λ), strictly increasing for λ ≥ 0, so it identifies λ. More
generally, differentiating the log ratio gives E₂,λ[T] − E₁,λ[T], where the
expectations use the λ-tilted laws. A strictly positive difference throughout
the domain is sufficient for a strictly increasing ratio; a strictly negative
difference gives a decreasing ratio. It is not implied merely by different
residence distributions. The finite checker reports candidate compatibility
under a stated absolute ratio error, not a confidence interval.

For a noninjective example, fraction 1 is concentrated at time 2, and
fraction 2 assigns probability 1/3 to time 1 and 2/3 to time 3. The ratio is
q/(1/3 + 2q²/3), with q = exp(-λ). Both q=1 and q=1/2 produce ratio 1, while
the distributions and rates differ. These exact witnesses correspond to λ=0
and λ=ln 2 per time unit. Measurement uncertainty admits a set of compatible
rates even where the noiseless ratio is strictly monotone.

The checker uses finite positive integer times and exact rational q values;
this is a computational subset of the continuous-rate argument, not a claim
that all possible rates have been scanned. Independently measured fraction
residence distributions, taxon identity, recovery efficiencies, uncertainty,
and source rights are needed to apply this model to pollen. No qualified
fraction-specific residence law for a named core is asserted here; exponential
survival remains a model assumption.
