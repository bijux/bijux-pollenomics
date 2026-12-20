# Conditional rbacon determination energy

The retained ABBO physical-rate protocol identifies rbacon 4.0.2 by its source
archive digest, six source radiocarbon controls, IntCal20, `normal=false`, and
`t_a=3`, `t_b=4`. It also declares a calendar surface anchor at depth 648 cm,
age -52 calibrated BP and error argument 30 years with calibration code zero.
That anchor is an artificial source-declared assumption, not a seventh
radiocarbon measurement. The source writer separately adds a broad, nonconstant
bottom pseudo-determination for extrapolation; it is not measured or a hard
minimum-age bound. The profile's stated `[-202,1000000]` calibrated-BP limits
are computational age limits, not field dates or the complete native state
support. Accumulation, memory, monotonicity and other source constraints and
priors remain separate.

For a determination with corrected observation `y`, curve mean `mu`, positive
variance `V`, and positive `a,b`, the inspected pinned native Student-t-shaped
energy is

```
U(y,mu,V) = (a + 1/2) * log(b + (y-mu)^2/(2V)).
```

For a calendar anchor, `mu=theta` and `V` is the squared declared error
argument (plus any declared reservoir variance). For a radiocarbon control,
`mu` is the source calibration mean and `V` is measurement/reservoir variance
plus the source curve uncertainty squared. `theta` is calibrated calendar BP;
the radiocarbon observation and curve mean use radiocarbon years. The source
energy is a contribution to its declared model, not by itself an authenticated
measurement distribution or a normalized posterior in `theta`.

For **fixed** `mu,V,a,b`, the kernel `exp(-U)` is integrable as a function of
the observation `y`. Put `z=(y-mu)/sqrt(2bV)`. Then its integral is
`sqrt(2bV) * b^(-a-1/2) * B(1/2,a)`, or equivalently
`sqrt(2*pi*V) * Gamma(a) / (b^a * Gamma(a+1/2))`. The normalized conditional
measurement density is therefore `C*exp(-U)`, where

```
C = Gamma(a+1/2) * b^a / (Gamma(a) * sqrt(2*pi*V)).
```

This is a Student-t law with `2a` degrees of freedom and scale
`sqrt(bV/a)`. It has a finite mean only for `a>1/2` and finite variance
`bV/(a-1)` only for `a>1`. For the anchor's stated parameters, the error
argument 30 is neither the resulting scale nor its standard deviation. The
native energy omits `log(C)`; if `V` varies with calendar age through a
calibration curve, `C` also varies, so adding it changes the relative values.
Neither interpretation should be substituted for the other without an explicit
model choice. A normalized measurement law does not automatically supply a
normalized age law, prior, joint likelihood or posterior.

The separate anchor control considers the isolated calendar kernel under an
explicit *hypothetical uniform prior* on the retained finite age limits, and
normalizes its truncated Student-t density with a CDF difference. This does not
reproduce native accumulation or memory priors, calibrate the artificial
anchor, or claim a native sampler rerun. Floating-point normalization and CDF
results are numerical evaluations; unresolved values are refused, not certified
as exact bounds.

The tests read the retained protocol once and check its digest. A separately
supplied source archive and IntCal20 file are hash-checked before a local Rcpp
observer calls the actual native calendar and IntCal energy classes. That
observer exercises both fixed and varying variances but runs no sampler. Hosted
coverage may omit these optional source files and then exercises only the
protocol-bound and mathematical controls; it must not be described as a native
replay. Source licenses, calibration interpolation behavior, scientific truth,
source uncertainty assumptions and empirical chronology remain separate.
