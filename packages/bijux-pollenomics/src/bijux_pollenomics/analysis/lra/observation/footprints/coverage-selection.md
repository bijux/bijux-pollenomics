# Conditional receiver coverage selection

Let disjoint atoms j have fixed nonnegative weights wⱼ and receiver supports Sᵢ
on the same declared atom axis. Weight may be area or area multiplied by an
independently chosen ecological importance; its units and source must be fixed
before selection. For receiver set A define `f(A)=Σⱼ wⱼ 1{j∈∪ᵢ∈A Sᵢ}`.
Its marginal gain from receiver i is the weight of atoms in Sᵢ not yet covered
by A. If A⊆B, the uncovered set under B is a subset of that under A, so
`f(A∪{i})−f(A)≥f(B∪{i})−f(B)`. Thus f is monotone and submodular.
Duplicate physical receivers need an independently qualified identity; merely
giving an alias another name does not add geographic union.

For a cardinality budget k, deterministic greedy repeatedly chooses the
largest marginal gain, breaking ties by receiver identity. If O is an optimal
k-receiver selection and Gₜ the greedy set after t steps, submodularity gives
`f(O)−f(Gₜ)≤k maxᵢ [f(Gₜ∪{i})−f(Gₜ)]`. Therefore the deficit contracts by
at least `1−1/k` at each step and `f(Gₖ)≥[1−(1−1/k)ᵏ] f(O)`. This
finite factor is at least `1−1/e`; no independent-sampling assumption enters.
The implementation enumerates all k-subsets for at most 16 receivers, returning
both the attaining optimum and greedy choices; it refuses malformed axes,
duplicate receiver IDs, negative weights and invalid budgets.

For six unit-weight atoms and k=2, let A cover {1,2,3,4}, B cover {1,2,5}
and C cover {3,4,6}. Greedy chooses A and then B, covering 5; B and C cover
all 6. The bound gives `5≥(3/4)·6`. The exact test checks both selections,
including deterministic tie behavior and a zero-weight case. This calculation
does not qualify any Swedish geometry, pollen kernel, physical site identity,
covariance or site-inclusion model; those remain separate requirements in
#2178. Larger candidate sets require a scalable separately validated solver.
