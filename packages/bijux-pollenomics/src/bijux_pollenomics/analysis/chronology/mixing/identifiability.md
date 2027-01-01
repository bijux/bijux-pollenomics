# Tracer and delay identification on finite grids

The accompanying exact rational checker describes synthetic experiments. It
does not estimate a mixing rate, calibrate a core, or establish that periodic
boundaries are physically appropriate. Qualified independent tracer inputs,
their depth registration, uncertainty, boundary conditions, and transport
evidence are needed for a source application. Replicate cores with unknown
input histories do not become known tracer inputs merely by being replicated.

## Known tracers on a periodic grid

For grid size n, let k be a nonnegative normalized kernel, x a known tracer,
and y_i = sum_j k_j x_((i-j) mod n). At Fourier frequency m, the response is
Y_m = K_m X_m. Multiple tracers identify the complete kernel exactly if their
Fourier coefficients have no common zero. This condition is also necessary
for unrestricted real kernels: a common zero hides the corresponding real
sine or cosine perturbation. For normalized nonnegative kernels the conclusion
about a hidden perturbation requires it to remain in the admitted family; for
example an interior kernel permits a sufficiently small nonzero perturbation
of zero sum. Boundary kernels or finite-dimensional parameter restrictions
may identify parameters even when full kernel recovery fails. A parameter is
identified exactly when the response map is injective on its stated family.

The checker calculates the rank of the stacked exact response matrix, without
relying on floating-point Fourier zero tests. On four bins the known tracers
(1,0,1,0) and (1,1,0,0) have ranks two and three separately, but rank four
jointly. On two bins the constant tracer (1,1) has rank one: the normalized
kernels (1,0) and (0,1) have identical responses. These are known synthetic
inputs, not inferred pollen deposition histories.

With noise, Y_m/X_m amplifies a coefficient error by 1/|X_m|; for independent
tracers a joint least-squares estimate is controlled by the square root of
the sum of squared tracer amplitudes at that mode, under the stated Euclidean
noise norm. A positive lower bound on this quantity is required. Finite noisy
sampling and unobserved bins can destroy or weaken identification even where
the complete noiseless periodic response is injective. Zero extension and
truncation are different operators from periodic wrapping; their boundary
response must be checked under the actual observation schedule.

## Ecological and sediment delays

On nonnegative integer time, let ecological and sediment delays be finite,
nonnegative probability mass functions. Their linear convolution is the full
composite response to an impulse under zero extension. Swapping the two
different kernels (1/2,1/2) and (1/3,2/3) gives the identical full response
(1/6,1/2,1/3). This is nonidentification in a family containing both pairs,
not a claim that all prescribed families admit the same factorization.

If independent calibration fixes one factor in the finite candidate set, the
checker can compare the remaining complete responses. More generally, a known
nonzero finite polynomial factor cancels in the polynomial ring, identifying
the other finite factor from a complete exact convolution; a zero factor
cannot be cancelled. Probability kernels exclude zero and negative kernels.
The checker rejects them and compares the entire response, not only an observed
prefix. Two kernels (1/2,1/2,0) and (1/2,0,1/2) agree at the first sampled
point for an impulse but have different complete operators. Noise, censored
tails, and limited sampling require separate uncertainty and boundary models.
Qualified independent sediment and ecological delay measurements would be
needed before assigning a real observed delay to either process.

## A declared gap

For a separate zero-extended synthetic observation model, each sampled bin
belongs to one contiguous deposition segment. A declared gap produces no
observation and no transfer across the boundary. With equal two-bin mixing,
the histories `(1,0,0,1)` and `(1,1,0,1)` on segment labels `(0, gap, 1, 1)`
give identical sampled outputs `(1/2, missing, 0, 1/2)`, despite different
histories during the gap. A unit impulse kernel reproduces the values on each
observed segment. Neither missing sediment nor the signal within it is inferred
from this demonstration; the model's no-transfer boundary and chronology must
be justified independently for a real core.
