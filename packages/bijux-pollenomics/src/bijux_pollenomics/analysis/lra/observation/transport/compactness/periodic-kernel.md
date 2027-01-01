# Compactness and a periodic transport control

Let (Ω,μ) and (Z,ν) be finite-measure spaces and k∈L²(Z×Ω). Define Tf(z)=∫Ω k(z,x)f(x)dμ(x). Cauchy–Schwarz gives ||Tf||²₂≤||k||²₂||f||²₂. Approximation of k in L² by finite sums of product functions yields finite-rank operators converging to T in operator norm, so T is Hilbert–Schmidt and compact. On separable L² spaces the nonzero singular values of an infinite-rank compact operator tend to zero. Unit singular vectors have image norms tending to zero, so no uniformly bounded inverse exists on the full range. Zero modes imply noninjectivity; a finite-rank operator has finitely many nonzero modes, and its inverse on its finite-dimensional nonzero subspace is bounded. These statements require the declared spaces and do not automatically establish properties of a physical pollen model.

For an independently checkable synthetic example, use the unit circle Ω=Z=[0,1] with dimensionless length, Lebesgue measure and normalized periodic kernel

`k(z,x)=(1−r²)/(1−2r cos(2π(z−x))+r²)`, with r=1/2.

Its Fourier series is `1+2Σₙ≥1 rⁿ cos(2πn(z−x))`; the denominator is positive and ∫k(z,x)dx=1. Its mode gains are r^|n|, so the squared L² kernel norm and Hilbert–Schmidt norm are `1+2Σₙ≥1 r²ⁿ=5/3`. The infinite-rank spectrum tends to zero, while every finite spectral truncation is explicit. `mode_gain` and `truncated_hilbert_schmidt_squared` give exact rational controls; the latter converges upward to 5/3. No numerical spectral fit is treated as proof.

The diagonal-singular kernel |z−x|⁻¹ᐟ² on the unit square is outside this L² class because the integral of its square diverges; this alone does not establish that every associated operator is unbounded. Nor does compactness rule out a stable finite-dimensional contrast or regularized recovery. Maintained receiver geometry, kernel units, admissible domain and evidence that its kernel is square-integrable remain unqualified; see #2550 and #2564. The synthetic operator is not a certified Swedish transport law.
