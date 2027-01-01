# Fitted pollen residuals on matched support

For count vector `n` on a declared taxon axis and positive admitted total
`N = sum(n)`, let observed proportions be `o_i=n_i/N`. For a closed fitted
prediction `p`, this diagnostic preserves signed residuals `p_i-o_i` by taxon
and computes `TV = sum_i |p_i-o_i| / 2`. The recorded sample, regional
background, basin geometry and time-window identifiers must be supplied with
the comparison. These identifiers are caller assertions; this finite
calculation does not authenticate source identity or prove that a background
was independently selected.

In a synthetic 100-grain sample, four indicators have one count each and
the background has 96. A model predicting 2% for each indicator and 92% for
the background has signed residuals `(+1,+1,+1,+1,-4)` percentage points.
Their sum is zero by compositional closure, yet all four indicators have the
same positive error and total variation is four percentage points. A fitted
prediction equal to observed proportions has zero residual on the same support.
The indicator subtotal describes a chosen grouping; it is not a calibrated
hypothesis test or a correction for multiple comparisons.

The exact comparison accepts rational predictions that close exactly; arbitrary
floating-point model output requires an explicit rounding and closure policy.
A binary-exact synthetic control passes a forward-deposition prediction to this
diagnostic and detects a deliberately perturbed kernel. This is an in-sample
synthetic diagnostic. Source-qualified Swedish sample,
background, basin and age-window links, the actual LOVE forward prediction,
independent held-out observations, a justified count model and coordinated
indicator-error reference remain necessary. A small or zero fitted residual
does not validate vegetation, a receptor geometry or a historical claim.

A further exact consumer control compares cover `(1/2,1/2)` with productivity
`(1,1)` against cover `(1/4,3/4)` with productivity `(3,1)`. Both give pollen
`(1/2,1/2)` and identical zero fitted residuals for counts `(1,1)`, despite
different cover. This modeled ambiguity addresses the context-sensitivity
question in #2158; it is not a qualified held-out observation or a claim that
these parameter alternatives apply to a Swedish site.
