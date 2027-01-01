# Region ordering under a shared nuisance

For a nonempty finite family of complete joint scenarios η, define
D(η)=R₁(η)−R₂(η). Strict first-region dominance throughout this declared
family holds exactly when the attained minimum D is positive. A zero minimum
is not a strict positive margin; a negative witness disproves universal
first-region dominance. The values are deterministic feasible alternatives,
not a probability distribution or a confidence interval.

For nuisance b∈{0,1}, let R₁=1+b and R₂=b. The marginal ranges [1,2] and
[0,1] overlap, but every jointly paired difference is 1: the shared additive
component cancels. Independently pairing the extrema would incorrectly admit
zero. A second family with paired values `(1,0)` and `(0,1)` has difference
bounds [−1,1] and witnesses both directions. An empty family or missing
region value is refused rather than silently dropped. `difference_bounds`
returns exact extrema with source scenario identifiers; these are synthetic
witnesses, not qualified Swedish regions.

This advances the shared-nuisance ordering obligation in #2160. Source-matched
masks, chronology, model support and a justified common nuisance family remain
necessary before a national or regional direction can be reported.
