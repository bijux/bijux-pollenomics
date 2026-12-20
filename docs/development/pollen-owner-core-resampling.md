# Conditional pollen and core resampling

These bounded sensitivity laws require a caller-declared population, unique
native sample-owner identities, and an explicit physical-core partition. Each
owner has a positive two-taxon count panel. Probabilities are nonnegative exact
fractions summing to one; the sampler neither infers them from sample size nor
asserts that the declared draws represent the field process. A sample owner may
belong to only one declared core; duplicate owner or core identities are
refused. Native physical identity and completeness remain source premises.

For a clumped-grain example, draw `G` independent categorical clump labels with
first-taxon probability `p`, and repeat each label for `b` grains. Then the
first-taxon count is `b K`, where `K` is binomial with parameters `G,p`.
Binomial normalization gives total mass one, expectation `Gb p`, and variance
`G b² p(1-p)`. The independent-grain comparator at equal total `N=Gb` has
variance `N p(1-p)`; they agree when `b=1`. The calculation is a specified
working law, not evidence that actual grains occur in homogeneous clumps.

For owner or physical-core bootstrap, each ordered `d`-draw sequence `s` has
probability `product_j w[s_j]`. Each selected unit contributes its complete
represented counts, including bootstrap multiplicity. If its first and total
counts are `A_s` and `T_s`, respectively, then the expected pooled fraction is
`sum_s probability(s) * A_s/T_s`. The denominator is positive by admission.
This is generally different from `E[A_s]/E[T_s]`; unequal block sizes make the
distinction visible. Uniform weights reproduce the uniform finite baseline;
nonuniform weights and selecting whole core blocks are separately declared
alternatives. Enumeration is capped at 4 cores, 8 owners per core, 4 draws and
4,096 ordered outcomes; exact denominators and random-selection resources are
bounded in the API.

The BÖKE source adapter invokes the maintained actual pooled REVEALS host and
checks its output and the exact uniform three-owner baseline. It records the
source and request digests, four actual product manifests, the native owners,
physical collection unit, count population, probabilities, factors, seed,
Python RNG and version, and each finite draw's selected owners and pooled
counts. Each sampled pooled panel is also compared with the maintained REVEALS
calculation. It compares exact declared and uniform expectations and includes
source-identified clump examples. The source has three selected samples in one represented Neotoma collection
unit. Treating that unit as one physical block is an explicit premise; links
to the actual physical coring sections and geometry remain unresolved. Under
that premise its core-block law is degenerate; the unequal multiple-core
example is synthetic. Fixed model factors, point-age selection,
source identity, assumed draws and finite realized draws have separate scopes.
The receipt does not establish independence, source completeness, source
validity, uncertainty calibration or a multisite population. No seed is
selected to obtain a desired result. Reordering the represented roster leaves
canonical seeded selections unchanged in the same Python runtime; portability
across runtime versions is not asserted.

An on-demand receipt and actual pooled products can be generated under the
repository's artifacts directory, for example:

```sh
python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.resampling_laws \
  --repository . --output artifacts/bokesjon-owner-resampling \
  --seed 19 --replicates 12
```

The output directory must be absent. `--owner-weight OWNER=NUM/DEN` can be
repeated once per retained owner to declare a nonuniform law. Without these
options the three owners have equal probability. The exact law and the finite
seeded draws are reported separately.
