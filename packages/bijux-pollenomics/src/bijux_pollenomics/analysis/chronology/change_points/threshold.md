# A conditional finite change-point rule

Let samples be at ordered, equally spaced, synthetic calendar times
`tᵢ=iΔ`, `i=0,…,n−1`, with `Δ>0`, and let `xᵢ∈[0,1]` be piecewise
constant on those samples. A modeled change is assigned to the interval
`(tᵢ₋₁,tᵢ]`; its reported index `i` is the **right sample**, not a claim
of exact subinterval calendar timing. Suppose every constant segment contains
at least `m≥1` samples, every actual jump has magnitude at least `J>0`, and
all observations satisfy `|yᵢ−xᵢ|≤ε`. With a positive threshold `q`, the
rule reports index `i` iff `|yᵢ−yᵢ₋₁|>q`.

If `2ε<q<J−2ε`, every nonchange difference is at most `2ε<q`, while every
change difference is at least `J−2ε>q`. The rule therefore returns exactly
the represented sampled changes and localizes each to its declared adjacent
sample interval. This proves neither an unobserved subinterval time nor
recovery when errors, chronology, temporal averaging or minimum jump fail
the stated premises. The implementation checks all finite hypotheses before
the certificate is applied; an observed series alone does not authenticate
them. A missing sample returns unavailable, not an interpolated change.

The [synthetic figure](threshold.svg) depicts the checked sequence
`x=(1/10,1/10,4/5,4/5)`, observations `(1/5,0,7/10,9/10)`,
`ε=1/10`, `J=1/2`, `q=1/4`, `m=2`. It identifies the interval ending at
sample 2. A jump from `2/5` to `3/5` can be hidden by two observations of
`1/2` within error `1/10`; it violates `q<J−2ε`. The sequence `(0,1,0,0)`
has a one-sample middle segment and violates `m=2`, so the separated-segment
claim does not apply. A boundary pair can be reported at index 1 under its
own shorter-segment assumption; an absent middle sample is unresolved.
These are synthetic calendar indices, not calibrated BP ages.

## One smoothing likelihood comparison

For a unit step `x_θ(t)=1{t≥θ}` on the entire real time line and a causal
uniform kernel of width `w>0`, the modeled mean is
`F_θ(t)=min(1,max(0,(t−θ)/w))`. The kernel support is exactly `[t−w,t]`;
using a finite core instead would require a specified boundary extension.
With independent Gaussian observation errors of known variance `σ²>0`, the
joint likelihood over finitely sampled times is proportional to
`exp(−Σ(yᵢ−F_θ(tᵢ))²/(2σ²))`. For two fixed candidate onsets, its expected
log-likelihood separation is `Σ(F_θ−F_θ′)²/(2σ²)`.

At the single sample `t=1/2`, onsets `θ=0` and `θ′=1`, width `w=2` and
variance 1, the smoothed means are `1/4` and `0`, giving separation `1/32`.
For an unsmoothed direct observation at the same time, the means are 1 and
0 and separation is `1/2`. The code checks both kernel boundaries and these
exact rational values. This is one specified comparison, not a theorem that
smoothing always reduces information for all designs or models.

No maintained chronology consumer has been shown to match these error,
step and mixing assumptions; no Swedish dates or source rights are inferred.
Calendar orientation, core-depth support and actual shared chronology remain
unqualified. Coordinate #2116, #2555 and #2583.
