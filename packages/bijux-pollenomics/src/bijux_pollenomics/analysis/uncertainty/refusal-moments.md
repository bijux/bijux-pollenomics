# Conditional moments and refused draws

Let `A` denote admission and `X` be a square-integrable outcome that is
well-defined for both admitted and refused draws. When `0<P(A)<1`, total
expectation is `E[X]=P(A)E[X|A]+P(Aᶜ)E[X|Aᶜ]`; total variance is
`Var(X)=E[Var(X|A)]+Var(E[X|A])`, with conditioning on the binary event.
At admission probability zero or one, the zero-probability branch has no
conditional mean; its weighted term is omitted rather than divided by zero.
This is an identity under the **declared joint law**, not an empirical
assessment of the Swedish reconstruction.

In a synthetic two-draw law, both draws have probability `1/2`, with
admitted change `+1/4` and refused change `−3/4`. The admitted-only mean is
positive `1/4`, but the unconditional mean is `−1/4`; the refusal is
outcome-dependent and the full variance is `1/4`. In another four-draw law,
admitted outcomes 0 and 2 and refused outcomes 1 and 3 have equal masses.
The overall mean is `3/2`, the within-admission contribution is 1 and the
between-admission contribution is `1/4`, totaling variance `5/4`. Tests
include both zero and unit admission probabilities.

These calculations require an outcome for each modeled draw. If a refused
scientific computation has no meaningful `X`, it is left missing. The
checker reports no unconditional mean or variance. A separately supplied
hypothetical outcome domain `[L,U]` yields only outer bounds on the mean:
known weighted outcome sum plus missing probability mass times `[L,U]`.
That domain and the missing-outcome interpretation must be justified; it is
not permission to treat an invalid vegetation value as a real result. An
exact fully specified law yields a degenerate mean bound. Source draw IDs
must be distinct, probabilities positive and normalized, and accepted draws
must have values.

Actual shared donor, age, productivity and geometry draw identities, paired
admission, source-qualified probability laws and the Swedish outputs remain
unavailable in this control. It does not estimate Swedish coverage or assign
probabilities to unweighted scenarios. This advances the refusal-decomposition
obligation in #2134 without closing it.
