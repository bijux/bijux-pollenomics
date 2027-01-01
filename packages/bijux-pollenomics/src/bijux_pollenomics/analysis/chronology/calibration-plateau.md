# Local calibration-plateau likelihood

Consider an exact synthetic local calibration `μ(t₀+x)=μ₀+c xᵐ`, where
`m≥1` is an integer, `c≠0`, and the stated local age domain contains the
values being compared. For `n` independent measurements with common standard
deviation `σ`, the sample mean has standard deviation `ε=σ/√n`. Its Gaussian
likelihood is proportional to `exp(-[(ȳ-μ₀)-c xᵐ]²/(2ε²))`. Shared calibration
error or correlated observations would change this experiment and its rate.

When the data are generated at `x=0`, write `ȳ-μ₀=ε z` and
`x=(ε/|c|)^(1/m) u`. The standardized likelihood in `u` is then proportional
to `exp(-(z-sign(c)uᵐ)²/2)`, independent of `ε`. Thus the local likelihood
width is of order `ε^(1/m)`, or `n^(-1/(2m))` when `σ` is fixed and replicates
are independent. This is a likelihood scaling statement, not an assertion about
a posterior without a specified prior or about global identification. A higher
order local remainder requires the corresponding local asymptotic assumptions;
the implemented control is the exact power model.

For `m=2`, `c=1`, observed offset 1 and standard deviation `1/4`, age offsets
`-1` and `1` have identical maximum likelihood. Independent evidence is needed
to select a branch. The regular `m=1` control distinguishes those offsets;
its width is proportional to `ε` and its independent-replicate rate is
`n^(-1/2)`. Likelihood values are scaled by the Gaussian zero-residual value;
if a negative observation is compared with the nonnegative quadratic model,
this value is unattainable and the maximum over ages is less than one. Both
examples use arbitrary synthetic but consistent age and radiocarbon units; the
Gaussian calculations are numerical, not outward interval certificates.

The executable numerical domain accepts finite binary floating-point inputs,
positive noise and replicate count, and integer orders from 1 through 1024.
Calibration values and standardized residuals are evaluated using exact
rational representations of the supplied binary inputs, before the final
floating-point likelihood. Thus opposite-signed finite values do not overflow
during subtraction and a small power does not disappear before multiplication
by a large coefficient. A nonzero calibration value that cannot be represented
as a float is refused. The age width is evaluated on a logarithmic scale and
refuses overflow or a result rounded to zero; it is a numerical approximation,
not an outward-rounded enclosure. Likelihoods below floating-point resolution
can round to zero. These arithmetic protections do not extend the local
scientific model or establish its calibration domain.

A deterministic SVG of the quadratic likelihood can be regenerated from the
repository root with the package on `PYTHONPATH`:

```sh
mkdir -p artifacts
PYTHONPATH=packages/bijux-pollenomics/src python -m bijux_pollenomics.analysis.chronology.calibration_plateau > artifacts/calibration-plateau.svg
```

No source-qualified calibration curve, curve uncertainty, radiocarbon
measurement or archaeological age is asserted. Applying this result requires a
named curve, documented local derivatives and error covariance, relevant age
support and, for posterior statements, an explicit prior.
