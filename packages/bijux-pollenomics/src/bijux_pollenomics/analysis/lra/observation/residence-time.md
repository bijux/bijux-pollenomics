# Conditional residence-time filtering

On integer time, let `kₙ≥0`, `Σₙ≥0 kₙ=1`, and define a causal convolution
`yₜ=Σₙ≥0 kₙxₜ₋ₙ`. For a two-sided bounded sinusoidal input and absolutely
summable kernel, using `xₜ=exp(iωt)` gives response
`H(ω)=Σₙ≥0 kₙexp(-iωn)`. A mode with `H(ω)=0` is irrecoverable from that
complete noiseless output under the stated model. A nonzero transfer is not
an exact null mode, though small magnitude amplifies error. Initial boundaries,
sampling, transport and input regularity must be declared; an added fixed
travel delay multiplies `H` by a unit-modulus phase and does not remove zeros.

The two-tap kernel `(1/2,1/2)` has `H(π)=0`. The nonnegative input histories
`1+a(-1)^t` and `1-a(-1)^t`, `0<a≤1`, therefore have identical complete
output under the steady two-sided convention. By contrast, for the normalized
geometric residence kernel `kₙ=(1-r)rⁿ`, `0≤r<1`,
`H(ω)=(1-r)/(1-r exp(-iω))` has no zeros and minimum magnitude
`(1-r)/(1+r)` at `π`. With `r=9/10`, that magnitude is `1/19`, small but not
zero. For the two `±a` Nyquist hypotheses and scalar absolute output error
`≤δ`, the error intervals are disjoint exactly when `a|H(π)|>δ`; equality
still permits overlap. For `δ=1/100`, the strict amplitude threshold is
`19/100`. This is a model- and noise-specific bound, not a universal time scale.

Separately, finite histories use zero extension before and after the represented
signal. With `(1/2,1/2)`, a one-bin event `(0,1,0)` is invisible at sample 0
but contributes `1/2` at sample 2. The finite-sampling result is not the same
boundary condition as the steady spectral example. Physical inflow, tracer
provenance, residence times, uncertainty and basin support are unqualified; a
hypothetical hydrological component must not be substituted for the maintained
airborne pollen model.
