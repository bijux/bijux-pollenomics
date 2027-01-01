# Genetic diversity and census density

Consider a single neutral diploid Wright–Fisher population with effective
size `Ne`, no mutation, migration or selection, and exactly `2 Ne` effective
gene copies in each generation. The initial derived allele count is fixed.
Each copy in the next generation independently draws a parental allele, so its
next-generation count is binomial with success probability `i / (2 Ne)`.
We sample `k` copies uniformly without replacement and report the complete
finite distribution of the number of derived copies, not only its mean or
heterozygosity. Census `N` is separately declared, with `N >= Ne`, and density
is `N / A` for fixed positive area `A`. This deliberately does not impose an
unjustified empirical relationship between effective and census sizes.

For `Ne=2`, `i=2`, `k=2`, the exact probabilities of 0, 1 and 2 derived
copies are `(1/4, 1/2, 1/4)`. Two histories with the same effective model
and census values 10 and 100 on area 10 therefore have exactly the same entire
specified sample distribution, including heterozygosity probability 1/2,
but densities 1 and 10 individuals per area unit. This equality follows
because the transition and sampling kernels do not contain `N`. It does not
claim that all genetic observations or all demographic models are identical.

An independently qualified census range can narrow the finite candidate set:
`[9, 11]` retains only the first synthetic history, whereas `[9, 101]` retains
both. These illustrative ranges are assumptions, not archaeological evidence.
A direct measurement with unknown representativeness or a genetic diversity
summary alone need not resolve census density. Effective size, census size,
migration and the sampling design are distinct quantities.

The maintained aDNA source catalog records source and sequence metadata, but
this calculation has not qualified a Swedish nuclear-genome sampling design,
a contemporaneous census or an independently bounded archaeological density
for these toy histories. No source observation or source-specific demographic
parameter is used. Qualified dated sampling, population structure, migration,
reference coverage and independently supported census evidence would be needed
to assess a historical case. Diversity is not converted to food demand.
