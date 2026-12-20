# Maher pollen score draws

`maher_counts` applies a signed score transform separately to the supplied
pollen count fractions. It draws one normal variate per taxon and returns
percentages; its `n` argument is retained for callback compatibility and does
not request repeated draws. `rMaher` first discards a metadata entry, so the
two entry points have different input contracts. The REVEALS callback consumes
these represented values and then applies PPE and deposition correction and
closure. This account describes an ideal model and the maintained represented
consumer; it does not establish an empirical pollen-count law or an error in a
retained reconstruction.

The legacy `rMaher` helper expects metadata followed by counts; a counts-only
caller therefore loses its first entry. Use `maher_counts` for counts-only
input. No compatibility behavior or historical draw is changed here.

## Exact score branches

For total `N > 0`, count fraction `p` in `[0, 1]`, and signed score `z`, define
`a = z^2 / (2N)` and `r = sqrt(p(1-p)/N + z^2/(4N^2))`. The ideal returned
fraction is

`q(z) = (p + a + z*r) / (1 + z^2/N)`.

The direct expression is used for ordinary cases. For `z < 0`, cancellation
can make it numerically unreliable. Since

`(p+a)^2 - z^2*r^2 = p^2 * (1 + z^2/N)`,

the same exact fraction is `p^2 / (p+a+abs(z)*r)` when that denominator is
positive; the limiting all-zero case is zero. The large-total branch divides
by `N` before forming the same terms and uses a hypotenuse for the root. These
identities concern exact arithmetic: a finite binary64 run can round,
underflow or be refused, and the branch proof is not a floating-point error
bound.

The implementation rejects nonfinite or nonpositive totals, totals below the
square root of the smallest positive *normal* binary64 value, and lost positive
pollen support before drawing. It switches to its large-total expression above
`sqrt(max_binary64 / 4)`. Depending on the branch, nonfinite intermediates or
results are refused after the normal draw has advanced the generator. These
limits describe the implementation; they do not prove that every admitted
floating-point result equals its real-arithmetic counterpart.

For `0 < p < 1`, this is the root with sign `sign(q-p) = sign(z)` of
`N(q-p)^2 = z^2 q(1-q)`. The score function
`z(q) = sqrt(N)*(q-p)/sqrt(q(1-q))` is strictly increasing on `(0,1)` because
its derivative has positive numerator `p + (1-2p)q`; hence the stated branch
is unique. At `p=0`, negative `z` gives zero and positive `z` gives
`z^2/(N+z^2)`. At `p=1`, positive `z` gives one and negative `z` gives
`N/(N+z^2)`. Thus an ideal symmetric continuous normal has a half-mass atom
at zero or one respectively. These are the declared transform's boundary
properties, not assertions of biological absence.

## Joint law, mean and closure

Assume independently distributed standard-normal scores `Z_i` and fixed
represented `p_i` and `N`. Before closure, the joint law is the product of
the coordinatewise pushforward laws `q_i(Z_i)`; it is not a multinomial draw.
The paired identity

`(q(z) + q(-z))/2 = 1/2 + (p - 1/2)/(1 + z^2/N)`

gives `E[q(Z)] = 1/2 + (p - 1/2) E[1/(1+Z^2/N)]`. For finite positive `N`,
the expectation in the multiplier is strictly between zero and one. The
ideal mean therefore shifts toward one half except at `p=1/2`; `p` is not in
general the mean of this transform.

The REVEALS consumer then divides each nonnegative draw by its positive PPE
and deposition factor and normalizes by the sum. That closure couples the
coordinates even when the pre-closure scores are independent; random shared
PPE can add further dependence. It is not generally valid to normalize
coordinatewise expectations to obtain the expected closed result. Source
precision, positivity and all-zero refusal remain the consumer's separate
runtime boundaries.

## Quantiles and coverage

A transformed normal quantile is a quantile of this declared pushforward
law, including its boundary atoms; it is not automatically a binomial
confidence statement. Coverage requires a separate data-generating count law
and an interval construction. For example, with one binomial trial, true
probability `1/10`, and score endpoints at `z=-2` and `z=2`, the observed-zero
interval is `[0, 4/5]` and the observed-one interval is `[1/5, 1]`. Only the
zero outcome covers `1/10`, giving exact coverage `9/10`, rather than the
central normal probability `P(-2 <= Z <= 2)`. This is a conditional arithmetic
example, not a claim about coverage or uncertainty in the retained study.
