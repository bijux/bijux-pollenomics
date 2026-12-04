# Changelog

## Unreleased

- Identify unresolved positive REVEALS cover with a dedicated refusal code
  ([#702](https://github.com/bijux/bijux-pollenomics/pull/702)).

- Refuse REVEALS realizations that lose positive cover to numerical underflow
  before display rounding ([#701](https://github.com/bijux/bijux-pollenomics/pull/701)).

- Reject unresolved masks, complex values and booleans in direct GPM inputs and
  dispersal-factor basin diameters before numeric conversion.

- Reject nonfinite propagated covariance and account separately for declared
  count, PPE and shared-input contributions instead of treating small numerical
  residuals as valid uncertainty.
- Preserve source-compatible dimension refusals for unsupported optimized LOVE
  ring shapes and single-taxon REVEALS wrappers; analytical and explicitly
  dimensioned forward models retain their separately qualified contracts.
- Provide outcome-free target preparation and retain optimizer convergence,
  declared support and negative estimates in the scientific result contract.
- Keep synthetic recovery/coverage checks and native R comparisons conditional
  on their actual equations and inputs; they do not certify field accuracy or
  undocumented biological parameter transfer.

- Adopt reviewed DISQOVER-derived numerical modules into the host workspace.
- Align package builds and release identity with host Hatch/VCS conventions.
- Introduce a narrow application facade and explicit numerical backend metadata.
- Preserve reference source, license, converted assets and scientific test lineage.
- Separate reconstruction, dispersal, workflows, models, provenance and artifact domains; expose only the governed facade.
- Remove standalone CLI and host product duplication; place exact R oracle tooling outside wheels.
- Match the source LOESS tree allocation limit, restoring the 1/d reference cases.
- Preserve distinct series coordinates, supplied-draw identities and timestamp-independent scientific identities.
- Refuse nonconverged optimized results with retained diagnostics and reject implicit percentage-draw conversion.
- Add validated homogeneous-local forward pollen deposition with separate local/regional mass diagnostics.
