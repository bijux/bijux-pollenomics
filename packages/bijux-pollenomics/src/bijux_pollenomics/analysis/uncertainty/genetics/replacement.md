# Conditional replacement detection under ascertainment

This is a synthetic finite binary-marker experiment, not Swedish individual
sequence data. A population of six haploid marker copies has one-frequency p;
we sample a copy uniformly with replacement, then admit marker 0 or 1 with
probabilities a₀ or a₁. Admitted frequencies are exactly `k/6` for integer
k∈{0,…,6}; an incompatible rational such as 1/7 is refused. The selection normalizer is
`Z=(1−p)a₀+p a₁`; it must be positive. Conditional on admission, the marker is
missing independently with probability m. The observed outcome law is

`P(missing)=m, P(0)=(1−m)(1−p)a₀/Z, P(1)=(1−m)p a₁/Z`.

These are stated experimental assumptions; they are not an assertion about
ancient DNA ascertainment or actual kinship. The declared model family below
contains only the listed p, selection, missingness and sample-time states. A
time coordinate is a nonnegative arbitrary year index: when it is unobserved,
any listed pair is compared; when independently known equal, only pairs at
one common time are compared. Empty comparable support is refused. The model
does not infer a chronology posterior.

| Family | p | a₀ | a₁ | m | Time | Observed (missing, 0, 1) |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| continuity | 1/3 | 1/2 | 1 | 1/5 | 1 | (1/5, 2/5, 2/5) |
| replacement | 2/3 | 1 | 1/2 | 1/5 | 1 | (1/5, 2/5, 2/5) |
| continuity, neutral selection | 1/3 | 1 | 1 | 1/5 | 2 | (1/5, 8/15, 4/15) |
| replacement, neutral selection | 2/3 | 1 | 1 | 1/5 | 2 | (1/5, 4/15, 8/15) |
| continuity, drift state | 1/2 | 1 | 1 | 1/5 | 2 | (1/5, 2/5, 2/5) |

The first two distinct population models induce identical laws, so no test of
this observed marker can distinguish them better than equal-prior average error
1/2. With neutral selection the total variation distance is 4/15 and the exact
best equal-prior error for the two simple laws is 11/30. For any finite
composite continuity and replacement families, minimizing total variation over
their declared pairs gives a valid lower bound `(1−min TV)/2` on worst-case
error: every test's maximum error is at least its average error for the
least-separated pair. It is not, without a separate proof, an achievable
minimax error for the full composite family. A concrete neutral Wright–Fisher
step draws six offspring marker copies independently with replacement from the preceding six. Starting with k=2
copies, `P(K′=3)=C(6,3)(1/3)³(2/3)³=160/729` and `P(K′=2)=240/729`;
both the drift and no-drift realized frequencies are therefore possible.
At time 2, conditioning separately on the realized allowed states k′=2 and
k′=3, allowing the drift state changes minimum variation to 2/15 and raises
that lower bound to 13/30. This is a worst-case conditional-state comparison,
not the unconditional drift-mixture law. Marginalizing the entire transition
gives expected next-generation frequency 1/3 for one random copy, as verified
by summing all seven exact transition probabilities. This is a finite
sensitivity experiment, not a general detectable replacement threshold. Setting m=1 removes all observed marker information;
Z=0 is refused rather than conditioned on an impossible sample.

For a separate fully observed cluster control, three related individuals in
one context share one binary latent marker exactly. Three independent contexts
instead draw independent markers with replacement. Comparing p=1/3 against
p=2/3, the best equal-prior simple-law error is 1/3 for three perfectly shared
markers but 7/27 for three independent contexts. The latter follows by the
exact majority rule: `3(1/3)²(2/3)+(1/3)³=7/27`. This is an extreme declared
kinship dependence model, not a claim about all relatives; genuinely unknown
cluster identity is refused. Independent observations in a given cluster or
independent sampling of physical sites cannot be inferred from record count.

No source-qualified allele-frequency panel, individual permission, ancient
sample times, relatedness model or ascertainment law is supplied. An actual
study needs those inputs, source-access rights and a defensible observation
model; it must not infer migration or cultivation from genetic replacement
alone. Compare observation semantics in #2585, uncertain source mixtures in
#2586 and testing bounds in #2653.
