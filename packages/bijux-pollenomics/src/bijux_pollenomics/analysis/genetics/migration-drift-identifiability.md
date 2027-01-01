# A finite migration–drift identification control

This synthetic model has `M` haploid gene-copy slots and one biallelic locus.
Given `k` derived copies, the next `M` copies are independent Bernoulli draws
with probability `q = (1−m) k/M + m s`, where `m` is the declared migration
fraction and `s` is a fixed donor frequency. No mutation or selection is
included. A sample at one named generation is drawn with replacement from the
final population, conditional on its frequency. The implementation uses
exact rational binomial transitions and sums over all represented states.
The finite parameter grid is stated below; it establishes no result for a
continuous parameter space or a real population.

| M | initial count | m | s | generation | sample copies | complete count law |
| --- | --- | --- | --- | --- | --- | --- |
| 2 | 1 | 0 | 1/2 | 1 | 2 | (3/8, 1/4, 3/8) |
| 2 | 1 | 1 | 1/2 | 1 | 2 | (3/8, 1/4, 3/8) |
| 2 | 1 | 0 | 1 | 1 | 1 | (1/2, 1/2) |
| 2 | 1 | 1 | 1 | 1 | 1 | (0, 1) |

The first two complete laws are equal despite distinct migration fractions:
both have `q=1/2` at the only transition. The latter two models give distinct
full laws, so this particular binary model family identifies its migration
contrast from the probability law, not from certainty about one realization.
The two observational-equivalence classes are explicitly conditional on the
chosen model, times and sampling experiment. Positive likelihood for one
observed count under two models alone would not establish equality of laws.

For zero migration and initial frequency `1/2`, let `Xₜ` be the finite
population frequency. Then `E[Xₜ]=1/2` and
`Var(X₂)=1/4 · (2/M − 1/M²)`, obtained by total variance from two binomial
transitions. Two replacement draws have `P(both derived)=E[X₂²]`. Thus the
exact first and second raw moments are `(1/2,7/16)` for `M=2`, and
`(1/2,23/64)` for `M=4`. These derivations independently check the executable
finite distribution. Equal first moments do not establish equality of full
sampling laws; the second moment distinguishes these two declared models.

A separate deterministic directed-mixture control begins with `(A,B)=(1,0)`:
A→B at weight `1/2`, then B→A at weight 1, yields `(1/2,1/2)`. Starting from
`(A,B)=(0,1)`, B→A at weight `1/2`, then A→B at weight 1 also yields
`(1/2,1/2)`. The first directional events oppose each other. Identical final
mixture frequencies alone do not identify their direction; sufficiently
resolved, source-qualified temporally ordered observations could distinguish
these stated histories. This mixing example is not a drift realization.

Permission-qualified temporal genetic samples, dated sampling and the joint
chronology and selection model needed for a historical inference are not
established here. Coordinate these uncertainties with #2198 and #1778. The
controls do not imply a migration event, its cause, cereal cultivation or
agricultural-cover change.
