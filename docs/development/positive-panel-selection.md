# Positive-panel selection under a fixed count law

This is a conditional model for the represented Nordic source roster, not an
estimate of its counting process. The retained candidate metadata identifies
sample and site owners; the direct-pollen scoring code admits an outcome when
its **pooled site/bin** closed-panel count is positive. It does not select each
individual sample by positive panel count. A positive bin alone does not ensure
a scored result: prediction availability and other gates remain separate. This
account's per-sample selection
is a hypothetical alternative and does not identify which retained samples
would have passed it. The pinned input identities do not establish physical
specimen identity, taxonomic truth, source accuracy or random sampling. The
account checks retained byte identities and declared owner membership; it does
not replay the historical preparation or prove that its roster was derived
correctly from the source.

For a declared fixed effort `n`, suppose each grain is independently drawn
from one categorical law with panel probabilities `p_1, ..., p_d`, outside
probability `p_0`, and `q = 1 - p_0`. Then the probability of a positive panel
count is `A = 1 - p_0^n`. For a panel vector `k` with `m = sum(k) > 0`,
its probability conditional on admission is

```
[n! / ((n-m)! product(k_i!))] p_0^(n-m) product(p_i^k_i) / A.
```

To derive the factorization for arbitrary fixed `n`, first choose which `m`
of the `n` positions fall in the panel. Their total has binomial mass
`choose(n,m) q^m p_0^(n-m)`. For each positive `m`, distribute those positions
across the panel taxa: the conditional vector has mass
`[m! / product(k_i!)] product((p_i/q)^k_i)`. Multiplying these two factors
recovers the unconditioned count-vector mass above. Removing `m = 0` and
dividing by the sum of the remaining binomial masses, `A = 1 - p_0^n`, gives
the admitted vector law.

For each taxon, write its count as the sum of `m` categorical indicators. Each
indicator has expectation `p_i/q`; linearity therefore gives
`E[K_i/m | M=m] = p_i/q` for every `m > 0`. Averaging this constant over the
admitted distribution of `M` leaves the same conditional composition mean.
This derivation assumes `q > 0` and fixed, independent, identically distributed
grain draws. The implementation uses exact rational arithmetic and tests the
complete finite outcome law on small independently enumerated cases. These
statements do not establish a confidence interval, empirical model fit or any
consequence of an outcome-dependent stopping rule. When `n = 0` or `q = 0`,
admission has probability zero and the conditional law is undefined.

For a caller-declared mixture with prior weights `w_s`, the joint probability
of source `s` and admission is `w_s A_s`. Summing these joint probabilities
gives `P(admission) = sum_t(w_t A_t)`; dividing each joint probability by that
positive total gives the admitted source weight `w_s A_s / sum_t(w_t A_t)`. Thus differing panel
mass or effort changes source representation even when within-panel fractions
have the same conditional expectation. The model reports those posterior
weights and their weighted conditional composition. Priors, full categorical
weights, effort and `fixed-iid` sampling are all caller declarations; they are
not fitted from the retained records.

The Python API `assess_samples` checks explicitly named sample scenarios against
the retained sample-owner roster before calculating. `assess_pooled_bin` checks
that a supplied site/bin is a retained candidate and supplied samples belong to
that site. It does **not** establish that those samples belong to that bin or comprise
the complete bin roster.
Pooling into one multinomial requires the caller to declare both common full
categorical probabilities and independence across sample boundaries; the total
effort is the sum of declared efforts. These extra assumptions, the sample/bin
membership, and the categorical law are not validated by source pins. The
actual scorer can include an outside-only sample in an admitted positive bin.

A hypothetical sample account can also be requested from a JSON scenario file:

```sh
python -m bijux_pollenomics_dev.source_completion.nordic.positive_panel_source \
  --repository . --scenarios artifacts/positive-panel-scenarios.json
```

The file must contain `sampling: "fixed-iid"` and a nonempty `scenarios` array.
Each entry supplies `country`, a retained `sample_id`, integer `effort`, 17
integer `weights` (outside first, followed by the 16 returned taxon-axis terms)
and an exact `prior` string such as `"1/2"`; priors sum to one. Efforts are
limited to 128 and each weight is a nonnegative integer below 2^32. The account
prints a fresh result and does not modify or replace retained scientific products.
