# Effective size under uncertain joint sample times

The finite control uses the neutral, closed diploid Wright–Fisher model in
`density-identifiability.md`. Initial derived frequency is one half for each
candidate: `Ne=1` has one derived copy out of two; `Ne=2` has two out of four.
There is no migration, mutation or selection. A genetic summary is the count
of derived copies in a fixed-size uniform sample without replacement. Two
independent replicate populations are sampled, conditionally independently
given their times. The joint time law gives probability 1/2 to `(1, 1)` and
1/2 to `(2, 2)` generations; the two dates are coupled, not independent. This
is not a same-population serial sample or an ancient cohort's fitted law.

When each replicate contributes one copy, both candidates give every ordered
pair of observations probability 1/4, after marginalizing the stated joint
time law. Thus these two complete distributions are exactly equal; a single
trajectory, equal moments or overlapping likelihoods alone would not prove
this. The conclusion is restricted to this experiment and nuisance law.

With two sampled copies per replicate, the full laws differ. Exact total
variation is 11/128. For these two simple hypotheses with equal prior weights,
any decision rule has average error at least `(1 - TV) / 2 = 117/256`, with an
optimal likelihood-ratio rule attaining the bound. This is finite-experiment
weak discrimination, not an empirical confidence interval for a Swedish
population. In the unequal-size case the sample sizes are legal because the
smallest effective population has two gene copies. The checker retains exact
rational probabilities and refuses invalid or unnormalized joint time laws.

Applying such an experiment to qualified ancient genomes requires source
permissions, independent sample identity, ploidy and genotype uncertainty,
actual jointly calibrated sampling dates, a population/kinship design, and
justified drift, migration and mutation assumptions. The repository source
metadata alone do not establish this particular experiment or time law. No
source genomic observation is asserted here and effective size is not a
census count or estimate of agricultural demand.
