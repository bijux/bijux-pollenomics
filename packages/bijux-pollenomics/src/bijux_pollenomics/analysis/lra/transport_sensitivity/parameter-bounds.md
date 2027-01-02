# Conditional transport-parameter sensitivity

Let `(X,μ)` be a fixed finite-measure source domain, with a measurable
nonnegative deposition density `k(x;v)` and a common physical unit for its
integral `K(v)=∫X k(x;v)dμ(x)`. At an admitted parameter value `v₀`, suppose
`k(x;v)→k(x;v₀)` for almost every `x` as `v→v₀`, and suppose one integrable
`g(x)` bounds `k(x;v)` for all admitted nearby `v`. Dominated convergence
then gives `K(v)→K(v₀)`. This is an integral statement; pointwise convergence
does not imply uniform convergence of the integrand. If `k` is differentiable
in `v` on a common interval and `|∂k/∂v|≤h(x)` throughout that interval with
integrable `h`, the mean-value theorem gives
`|K(v)-K(v′)|≤|v-v′|∫X h dμ`. A finite bound is not claimed without that
independently justified envelope. A constant family has zero change and can
use `h=0`. Changing the source domain or units is a different comparison.

On `X=(0,1)` with Lebesgue measure, `k(x;θ)=θ⁻¹ 1_(0,θ)(x)` for `θ>0`
and `k(x;0)=0` tends pointwise to zero at `θ=0`, but its integral is one
for every positive `θ`. The boundary point is measure-zero at each positive
parameter. Thus no common integrable dominating function near zero exists;
pointwise continuity alone does not justify interchanging limit and integral.

For a differentiable `K(v)>0` on the *entire* admitted interval and
`|d(log K)/dv|≤L`, the fundamental theorem of calculus yields
`|log K(v)-log K(v′)|≤L|v-v′|`. Exponentiation gives
`exp(-L|v-v′|)≤K(v)/K(v′)≤exp(L|v-v′|)`. If `K` can reach zero, the
logarithm and ratio are not admitted; a few positive evaluations do not prove
positivity or a derivative bound between them.

For an invented coefficient `K(v)=2^(-v/u)` on `0≤v≤u`, with the explicit
unit `u=1 m/s`, the logarithmic derivative has absolute value `ln(2)/u`.
At `v=0,u`, `K(u)/K(0)=1/2=exp(-ln 2)`, attaining the lower ratio bound;
reversing the endpoints attains the upper bound. This is an analytical toy
law, not a fitted pollen kernel. Its exact endpoints are `1` and `1/2`.
Since `ln 2=∫₀¹ (1+x)⁻¹dx` and the convex integrand lies below the chord
`1-x/2`, `ln 2≤3/4`. Thus `|K′(v)|≤3/(4u)` on this interval and the
endpoint difference `1/2` is bounded by `3/4`. The exact Python control
evaluates this one fixed mathematical toy and rejects arbitrary functions,
including functions with an interior zero or an uncertified derivative. It
does not accept a caller-supplied derivative as proof. The separate finite
endpoint checker cannot distinguish another function with the same endpoints
and an interior zero, or establish a derivative from two observations. The Lean
theorem `finite_change_bound` separately proves
the finite-sum triangle bound for supplied component enclosures in common
integer units. A second Lean proposition proves the chord-margin numerator
`t(n-t)≥0` for rational `x=t/n` in `[0,1]`; the denominator
`2n(n+t)` is positive for `n>0`. The exact test checks the displayed chord
identity on representative rational points. These propositions do not prove
the real-analysis premises or connect a toy law to a physical source.

Reproduce the exact toy report and refusal controls with:

```sh
python -m bijux_pollenomics.analysis.lra.transport_sensitivity.parameter_bounds
pytest packages/bijux-pollenomics/tests/unit/analysis/lra/transport_sensitivity/test_parameter_bounds.py
```

The maintained `gpm_values` function uses nonnegative distance in metres,
positive fall and wind speeds in m/s, and positive diffusion and turbulence
parameters. It evaluates a remaining-airborne exponential. `gpm` samples it
on a fixed distance grid and fits `Loess1D`; lake-annulus calculations consume
that fitted curve. The analytic derivative of the underlying exponential
does not by itself enclose the fitted-curve, quadrature or annular response.
The LSM path rounds the fall speed using `r_round(..., 2)`, maps it to one
of finitely stored models and evaluates that selected `Loess1D`; it does not
interpolate continuously between fall-speed tables. Values at a few knots do
not establish positivity or differentiability across speed-bin boundaries.
The reviewed source on main `2bf00b4f218c43e91bc85c2984f06055d925eca5` is
`packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/dispersal/kernels.py`
(SHA-256 `edda8ea5729242c0ac42df5dd3f1ef926fb13aa5e2628063ad2976e128518a96`);
the `loess.py` and `rounding.py` SHA-256s are
`0b57c70ab04fa0860a377f46e4b4e92aedbbfd9e33b5ba821cac5130e6474dcb` and
`d4370f315599b5a87f8c87fbed1a89b0bac4f324dbd687a4d36e5d6cbe39e231`.

**Unresolved physical application:** no source-qualified fall-speed interval,
common wind and receiver domain, independent all-speed derivative enclosure,
or rounding/interpolation error certificate is supplied for these consumers.
The synthetic result is not a bound on a historical fall-speed estimate or
on Swedish vegetation. Source-compatible spline details belong with #1331,
and receiver/physical-model assumptions with #2169. No numerical claim about
an actual source-qualified interval follows from this toy certificate.
