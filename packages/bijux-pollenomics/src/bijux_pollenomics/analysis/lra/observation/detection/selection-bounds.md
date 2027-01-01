# Conditional pollen-presence selection bounds

A non-detection, an unavailable sample and an unreported taxon are distinct.
These calculations describe finite probability models; they do not convert
missing pollen rows into observed negatives or estimate cultivated area.

If a binary presence `Z` is observed perfectly *among available records*, let
`q=P(Z=1 | R=1)` and let the positive selection odds ratio be
`r=P(R=1 | Z=1)/P(R=1 | Z=0)`. Both selection probabilities must be positive.
Bayes' rule gives `q = rπ/(rπ + 1-π)` and hence
`π=q/(q+r(1-q))`. For attainable `r ∈ [1/2,2]` and `q=1/2`, the sharp
synthetic bounds are `[1/3,2/3]`. With `q=0` or `q=1`, the respective endpoint
is exact only under those positive-selection assumptions. Unknown or zero
selection probabilities are not assigned a numerical odds ratio.

This differs from the unconditional binary detection model `Y=RZ`. If
`q=P(Y=1)=πs` and the detection rate conditional on presence satisfies
`s ∈ [s_min,s_max]`, feasible prevalence is
`[q/s_max, min(1,q/s_min)]` when `s_min>0` and the interval is nonempty.
For `q=1/5` and `s ∈ [1/2,1]` it is `[1/5,2/5]`. If `q=0` and zero detection
is admissible, all prevalence values remain possible. This model does not
assume that loss is ignorable or that a detected grain proves cultivation.

For an observation with sensitivity `s` and specificity `c`,
`P(Y=1)=sπ+(1-c)(1-π)`. If `s+c != 1`, the stated probabilities identify
`π=(q+c-1)/(s+c-1)` when it lies in `[0,1]`. Either sign of the denominator
is allowed. If `s+c=1`, a matching `q=1-c` admits the whole interval `[0,1]`;
a different `q` is incompatible. The exact checker evaluates only supplied
joint sensitivity/specificity states, retaining feasible endpoint witnesses
implicitly as family members; it does not combine separately reported marginal
limits or infer unsupported calibration.

The examples and input families are synthetic. Swedish source protocols,
sample populations, laboratory reporting completeness and externally justified
selection or detection calibrations remain necessary before applying these
bounds to a real site or drawing a land-use conclusion.
