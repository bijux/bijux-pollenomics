# Paired rounded-figure sensitivity

`paired_figure_sensitivity.retained_bounds` checks the same retained Figure 6
account as `published_figure_comparison.check`. It reads each retained CSV and
report once, requires the recorded SHA-256 identities, then applies the existing
label, denominator and source-account checks to those exact captured bytes.
The returned signed quantity is mean REVEALS absolute error minus mean pollen
absolute error, in percentage points. Negative values favor REVEALS under the
stated loss. This is a conditional comparison of another study's retained
printed labels, not a validation of this repository's predictions or proof of
source transcription or original values. No source values or new derived
results are published by this account. Existing source-use restrictions remain
in force; this calculation does not establish redistribution rights.
For an on-demand local calculation, call `retained_bounds(repository,
omitted=k)` with the repository root as a `Path` and an explicit nonnegative
integer `k`; it returns exact lower and upper `Fraction` values. The generic
`paired_bounds` function returns attaining witnesses for supplied intervals.

For each displayed whole percentage `v`, the hypothetical rounding model
admits every real value in the closed interval `[max(0,v-1/2), min(100,v+1/2)]`.
The shared observation and the two predictions have their own intervals, but
the observation is one value used by both errors. Closed ties are deliberately
permitted: this envelope does not assert the original figure's actual rounding
rule. A deterministic tie rule that excludes an endpoint may have a different
attainability claim. Distinct labels can vary independently in this model;
no joint compositional or biological constraints are inferred.

## Sharpness and witnesses

For a fixed observation `o` and prediction interval `I=[l,u]`, the minimum
possible `|x-o|` is the distance from `o` to `I`, attained by clamping `o` to
`I`. Its maximum is `max(|l-o|, |u-o|)`, attained at an endpoint. Hence the
minimum paired difference at `o` uses the nearest first prediction and the
farthest second prediction; the maximum reverses those choices. Each function
of `o` is continuous and piecewise linear. Its breakpoints lie among the ends
of both prediction intervals and their midpoints, where the farthest endpoint
can switch. On the closed observation interval, its extrema therefore occur
at an observation endpoint or an included breakpoint. The implementation
examines this complete finite set using exact fractions and returns the shared
observation and both predictions attaining each bound. This proves both
necessity and attainment for each declared closed interval; it is not a Lean
certificate or a proof that the Python implementation or source decoding is
correct.

Because labels are independent under this stated model, choosing each lower
(or upper) witness jointly attains the sum of lower (or upper) differences.
The caller may also declare a nonnegative integer `k` of omitted labels. Their
identities and actual values are unknown; the model permits each omitted
observation and prediction anywhere in `[0,100]`. Its paired difference is
between `-100` and `100`, attained by a shared endpoint observation with the
first and second predictions at opposite endpoints. Adding `-100k` or `100k`
and dividing by the declared matched-plus-omitted count gives sharp aggregate
bounds under that unrestricted model. `k` is supplied by the caller: it does not
infer a missing source roster, imply a full-panel comparison or establish
independence of biological samples.
