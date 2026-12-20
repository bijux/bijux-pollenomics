# LandClim output-group identification

The source is Fyfe et al. (2021), [*A full Holocene record of transient gridded vegetation cover in Europe*](https://doi.org/10.1594/PANGAEA.937075), PANGAEA, distributed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The source archive is identified by SHA-256 in `report.json`; the existing source archive remains the authority for its printed rows. `certificates.json` records the exact source-bound witnesses and selected grid identifiers. Its digest is recorded in the summary.

Across 25 windows, each of the 16 output columns has a unique binary grouping of the 31 printed taxon columns among assignments fitting every selected row within an absolute tolerance of 10⁻⁹. The complete 420-row fit is also checked in every window. The candidate grouping is the same in all 25 windows; the summary names its members, including ISTS. Floating-point linear algebra proposes each assignment and preconditioner; integer arithmetic checks the fit and strict separation. The Lean checker proves uniqueness for the represented finite matrix and witnesses. It does not verify the Python decoder or establish the historical transformation, source truth or ecological meaning of these group labels.

The squared printed standard errors were compared with the sum of squared member standard errors in all 168,000 window-row-group combinations, within an absolute tolerance of 10⁻⁹ in squared printed units. Exact residual maxima are recorded in the summary. Under the additional hypothetical model of **one 31-taxon equicorrelation matrix**, the intersection of the printed-value constraints gives the stated common-correlation bounds; its positive-semidefinite domain is −1/30 through 1. This is stronger than separately assuming common correlations within each group. The calculation does not establish historical independence, covariance estimation or the data-generating procedure.

The archived data and all printed-value comparisons are conditional on the retained source and the selected tolerances. They do not authenticate a historical script or recover the scientific definition of its groups.

To reproduce the source-bound analysis with the pinned archive, the development dependencies and a compiled `binary-grouping-checker`, select a new output directory:

```bash
PYTHONPATH=packages/bijux-pollenomics-dev/src python -m \
  bijux_pollenomics_dev.essd_reproduction.pft_covariance.group_identification \
  --repository "$PWD" --checker "$CHECKER" \
  --output "$PWD/artifacts/landclim-group-identification"
```

Set `CHECKER` to the executable's absolute path. The producer refuses an existing output directory and verifies the proposed witnesses before writing. Floating-point proposal choices can vary by numerical environment; the integer validation and scientific conclusions apply to the checked witnesses, not necessarily byte-identical regenerated certificates.
