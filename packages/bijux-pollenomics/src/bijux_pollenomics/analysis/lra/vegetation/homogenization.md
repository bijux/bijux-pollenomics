# Periodic vegetation under a fixed receiver

On physical domain x∈[0,1] (one length unit), take bounded periodic
vegetation `vₙ(x)=m+a h(nx)`, where h is integrable and 1-periodic,
`∫₀¹h=0`, and the declared m and a make 0≤vₙ≤1. Let the receiver density k be
nonnegative, in W¹,¹([0,1]), with K=∫₀¹k>0. Its normalized linear response is
`Rₙ=∫₀¹k(x)vₙ(x)dx/K`; the coarse average gives m.

Set H(t)=∫₀ᵗh(s)ds. Since h has mean zero, H is periodic and bounded. Weak
integration by parts gives

`∫₀¹ k(x)h(nx)dx = [k(x)H(nx)/n]₀¹ − ∫₀¹ k′(x)H(nx)dx/n`.

Thus `|Rₙ−m| ≤ |a| ||H||∞ (|k(0)|+|k(1)|+||k′||₁)/(nK)`.
This proves convergence for the fixed receiver and bounded periodic family;
the displayed rate depends on the separately assumed W¹,¹ regularity and
its norm. It does not assert convergence in the uniform norm of the source:
for h(t)=sin(2πt), the amplitude `||vₙ−m||∞=|a|` persists.

For m=1/2, a=1/4, h=sin(2πt) and k=1+x, `K=3/2` and direct integration
shows `Rₙ−1/2=−1/(12πn)`. The executable function returns the exact rational
coefficient of 1/π. In contrast, choosing a different normalized receiver
`kₙ=1+sin(2πnx)` for each n yields `Rₙ−1/2=1/8` for all n. Each kₙ is smooth
and nonnegative, but its derivative norm grows with n; no rate or uniform
convergence over this unconstrained receiver family follows. The source,
receiver and boundaries are synthetic and the coherent finite-domain integral
is not a numerical quadrature certification.

Actual Swedish source-resolution choices, vegetation periodicity, receiver
kernels and boundary/normalization support are not established here. These
calculations do not imply historical spatial homogeneity. Related source-area,
raster and functional-identification questions are #2552, #2570 and #2613.
