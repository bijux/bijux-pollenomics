# Selection sensitivity for a binary population

Let π be the population proportion in group 1, q its proportion among selected
individuals, and r the ratio of positive group-specific inclusion probabilities.
The declared selection model gives `q = πr/(πr+1−π)` and therefore
`π = q/(q+r(1−q))`. With a positive bounded ratio interval, this expression
is nonincreasing in r. Evaluating it at the upper and lower ratio endpoints
gives sharp population-proportion bounds. The checker supplies an attaining
pair of inclusion probabilities for each endpoint, with both in (0,1].

For the synthetic control q=1/2 and r∈[1/2,2], the attainable range is
[1/3,2/3]. A selected proportion alone does not establish either the ratio or
the target population. Without independently justified ratio bounds, values
arbitrarily close to either endpoint of [0,1] remain compatible when q is
strictly between zero and one. Unknown or zero inclusion must not be silently
replaced with a positive known probability. These group proportions do not
identify ancestry, population size, settlement, or agricultural land use.
Source-qualified inclusion probabilities and target definitions remain absent.
