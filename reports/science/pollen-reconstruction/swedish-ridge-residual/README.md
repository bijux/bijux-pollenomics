# A represented Swedish ridge fit and its residual

For the Bussjösjön held-out fold and bin −1, the [reader](../../../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_ridge/source.py)
fits the maintained CLR ridge model from the two pinned training profiles and
compares its model and prediction identities with a fresh execution of the
maintained prediction command. The target coordinate is used for prediction;
the held-out pollen profile is not opened by this fit. The example is a new,
prior-exposed development replay, not a reconstruction of the historical fit.

For the locally replayed model `915f836cdacb772d49536bc5233d522820bf5d702074f3de578bc69b4c109977`,
the exact rational interpretation of its binary64 design, centered responses,
penalty and coefficients gives a positive diagonal margin equal to the
represented penalty. The checker verifies each of the 16 exact normal-equation
solutions and residual bounds. Its Lean theorems establish a quadratic lower
bound, uniqueness, and the signed coefficient-error bound for the encoded
symmetric two-variable system. On this replay, the largest coefficient bound
is below 5.294×10⁻¹⁴. Using the represented target feature offsets, separate
host arithmetic bounds the corresponding exact linear predictor difference by
2.119×10⁻¹⁴. The reader prints the exact rational bounds, represented inputs,
integer claims, source digests and runtime versions for independent inspection.

These results do not prove the floating-point computation of the design,
encoding or host-side propagation, or an error bound after exponentiation and
closure. They do not establish ecological accuracy or independent vegetation
validation. The reader refuses a matrix outside its supported symmetric form.

The pinned historical prediction uses a different model identity and lacks the
current training-only scale provenance. Its Bussjösjön scale is
482.5870012915499 km; the new training-only scale is 927.2622007780084 km.
The historical producer used target-to-training distances, while the maintained
producer uses the two training centers. The historical prediction remains
untouched and is not certified by the new fit's residual. The retained
[study](../../../../docs/report/pollen-reconstruction/swedish-direct-pollen/REPORT.md)
and its source attribution remain the context for both comparisons.
