# Bijux Pollenomics LRA

An optional GPL-2.0-or-later scientific engine in the Bijux Pollenomics workspace.
The supported Python facade is `bijux_pollenomics_lra.api`. It provides typed
regional REVEALS, analytical and optimized LOVE, paired and exact-coordinate
series workflows, and homogeneous-local forward pollen prediction.

The current backend is **Python/NumPy/SciPy**. C++ adoption remains a measured
engineering decision; this package does not claim C++ execution. The exact-source
DISQOVER 0.9.14 oracle runs separately from the shipped numerical engine.

Pollen frames have a finite numeric coordinate in the first column and unique
named taxon count columns thereafter. The host retains canonical sample IDs,
units, chronology, parameter and geometry lineage. LOVE requires local pollen;
a model for predicting an unobserved site is a separate host experiment.
`run_lra` and `run_lra_series` take local pollen before regional pollen.

Use the host CLI to prepare inputs, execute analysis and register products.
This engine has no separate collection CLI or host product adapter. Numerical
results offer `.write(directory)` for their scientific tables and manifests.
Analytical LOVE uses the declared [nonnegative cover assumption](docs/reference/love-cover.md):
negative cover becomes zero, then each draw is normalized to a total of one
(100 percent). Raw equation summaries and outlier diagnostics remain available.
This assumption permits usable compositions; it does not establish field accuracy.
`ConvergenceError` preserves optimizer diagnostics while refusing a successful
result when any optimization run fails to converge. Candidate replay checks
objectives and wrappers; it does not establish optimizer convergence.

The optimized source-compatible profile refuses multi-taxon requests when the
first local ring contains terrestrial area, or when an evaluated final local
prefix leaves one nonzero-terrestrial regional ring. DISQOVER 0.9.14 drops matrix
dimensions and recycles taxon deposition in those cases; silently returning the
Python matrix calculation would misstate source parity. The refusal code is
`unsupported_source_ring_dimensions`. Zero-land local prefixes remain skipped;
a zero-land regional remainder contributes zero. This limitation does not apply
to analytical LOVE or the explicitly dimensioned forward-deposition equation.

The package follows host Hatchling/hatch-vcs release tags. Installed metadata
identifies the engine build; an unbuilt checkout reports `0+unknown`. See
[architecture](docs/architecture.md), [scientific validation](docs/validation.md),
and the source [compatibility notes](docs/reference/source-compatibility.md).

The original GPL source is retained under `vendor/`. `NOTICE` records authorship
and distribution obligations. Optional loading alone does not establish legal
compatibility of a combined redistribution.

The same source wrapper cannot summarize a single taxon in REVEALS. This
profile refuses that upstream computation with
`unsupported_source_taxon_dimensions`, including LOVE requests that internally
recompute REVEALS. This is a source wrapper shape limitation, not a claim that
single-taxon reconstruction is mathematically undefined. LOVE requests with
explicitly supplied regional-cover draws use a separately checked path and can
retain a single taxon.

For outcome-free target geometry, see [forward preparation](docs/reference/forward-preparation.md).

The [fixed-input homogeneous likelihood](docs/reference/homogeneous-likelihood.md)
provides a separate convex point estimator with explicit numerical gap,
conditioning and budget diagnostics. It requires declared local coefficients
and regional deposition; it does not replace source-compatible LOVE or infer
geometry and uncertainty from a successful fit.

The workspace `test-all` targets run the LRA Python test suite, including slow
cases, while retaining the package's `not live_r` selection. They do not certify
DISQOVER source parity. The separate `test-live-r` target requires the pinned R
runtime, source archives and provisioning receipt; an arbitrary installed R is
not equivalent. The fast `test-ci` target keeps its existing selection.
