# Finite spatial and pollen-count mixtures

`finite_counting_mixture` describes a caller-declared finite law: atom `a` has
nonnegative exact mass `w_a` and a closed pollen probability vector `p_a`.
The masses must sum to one. Given the atom, a fixed positive effort `N` is
assumed to produce independent categorical draws with those probabilities. The
atom, effort and their evidence digests are represented identities; this model
does not establish that the spatial law, independence or any field source is
correct. A positive-mass refused atom withholds all unconditional quantities.
A zero-mass refusal remains visible but contributes nothing. The bounded
implementation accepts at most 16 atoms, 8 taxa and effort 64. Reduced mass
and probability denominators are limited to 64 bits. Thus even a valid
represented binary64 composition can be refused after rational reclosure;
this is a resource boundary, not evidence that its source is invalid.

Let `C` be the count vector, `Y=C/N`, and `mu=sum_a w_a p_a`. Conditional on
an atom, the multinomial law has `E[Y|a]=p_a` and
`Cov(Y|a)=(diag(p_a)-p_a p_a^T)/N`. Total expectation and total covariance
therefore give

```
E[Y] = mu
Cov(Y) = sum_a w_a ((diag(p_a)-p_a p_a^T)/N
                    + (p_a-mu)(p_a-mu)^T).
Pr(C_i <= k) = sum_a w_a sum_{j=0}^k binom(N,j) p_ai^j (1-p_ai)^(N-j).
```

These identities apply generally under the declared finite mixture and iid
counting assumptions. Averaging atom probabilities before sampling removes the
between-atom covariance and does not generally preserve the mixture CDF.
Alternative joint atom couplings can have identical taxon marginals but
different cross-taxon covariance. Increased effort can narrow an interval
under a biased assumed probability while its true coverage decreases. These are
conditional mathematical statements, not claims of calibrated field coverage.
No combined interval is emitted by this diagnostic.

For a **single paired atom** with categorical distributions `p` and `q`, set
`delta=TV(p,q)`. Couple each iid trial so it differs with probability `delta`.
The probability any of `N` pairs differs is `1-(1-delta)^N`, which bounds the
TV distance of the resulting count laws by data processing. The same bound may
be averaged across corresponding atoms only when atom weights are identical
and the pairing itself is declared. Different atom weights or rosters require
an additional coupling term; this function does not supply one.

`from_spatial_result` binds an actual represented spatial result and its atom,
source, prediction, temporal-support and law identities to this conditional
calculation. The caller holds the expected result digest. A digest checks
represented bytes, not external provenance or scientific validity. The adapter
first checks each successful represented pollen vector using the maintained
composition validator, then converts its binary64 values to exact fractions and
recloses them rationally. This is an explicit hypothetical representation
profile; it is not bit-for-bit the observation consumer's binary64 closure.
The synthetic producer and observation-consumer tests check the boundary, not
a real spatial distribution or a numerical proof of either implementation.
