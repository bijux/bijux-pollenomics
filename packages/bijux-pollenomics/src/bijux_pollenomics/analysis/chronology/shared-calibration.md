# Shared calibration and prior sensitivity

For candidate event times `T=(T₁,…,Tₙ)`, consider the conditional observation
model `Yᵢ=C(Tᵢ)+U(Tᵢ)+εᵢ`. Here `C` is a declared mean curve, the finite vector
`U(T)` is Gaussian with mean zero and covariance `K(Tᵢ,Tⱼ)`, and measurement
errors `εᵢ` are independent centred Gaussians with positive variances `σᵢ²`.
The process and measurement errors are independent. Integrating the Gaussian
vector gives `Y | T ~ N(C(T), K(T)+diag(σᵢ²))`. Its log likelihood is
`−[n log(2π)+log det Σ+(y−C)ᵀΣ⁻¹(y−C)]/2`, where `Σ` is that conditional
covariance. Since the entries of `K` depend on `T`, the covariance and its
determinant must be recomputed when candidate ages change. A covariance
function and measurement law are assumptions, not consequences of matching
calendar labels.

The executable synthetic kernel `K(s,t)=τ² exp(−|s−t|/ℓ)` has nonnegative
variance `τ²` and positive length scale `ℓ`. Its age and length units must
match. The Gaussian implementation refuses asymmetric, nonfinite or
numerically negative-eigenvalue calibration covariance inputs. It uses binary64 linear
algebra; a numerical positive-semidefinite check and likelihood are not
certified outward enclosures. Neither this kernel nor its parameters identify
a particular calibration curve or laboratory record.

For a separate conditional cross-core model, let event times satisfy
`X=mₓ+aU+Eₓ` and `Y=mᵧ+bU+Eᵧ`, with centred shared error of variance `τ²`.
Assume independent residuals of variances `sₓ²,sᵧ²`, independent of `U`.
The law of total covariance gives `Cov(X,Y)=abτ²`; hence
`Var(X−Y)=sₓ²+sᵧ²+(a−b)²τ²`. Equal response cancels the shared contribution;
unequal response retains it. With `a=b=1`, `τ²=9` and residual variances
4 and 5, the difference variance is 9. Treating the same shared offset as
two independent offsets instead gives 27. With `a=2,b=1`, the variance is
18. Unknown shared variance is reported as unavailable, not zero. Shared
calibration does not establish independent cores, conditional independence or
the distribution of real event times.

`Pollenomics.SharedCalibration.equal_shared_error_cancels` checks the finite
exact-unit algebra `(a+c)+(b+c)−2c=a+b`. The Lean statement is only that
algebra: the Gaussian law, conditional-independence premise and variance
interpretation are not proved by the theorem. Rational values can be scaled to
common exact units. The executable controls independently calculate both equal
and unequal response cases.

Let two prior probability measures `P,Q` be absolutely continuous with
respect to a common dominating measure. For a common measurable likelihood
`L`, assume `0<m≤L≤M<∞` on the represented domain and write
`Z_P=∫L dP`, `Z_Q=∫L dQ`. Both normalizers are then positive. With total
variation `dTV(P,Q)=½∫|dP−dQ|`, splitting the difference of normalized
posteriors and applying the triangle inequality gives
`dTV(P_L,Q_L)≤min(1, 2M dTV(P,Q)/m)`. This is a conservative bound, often
vacuous; it does not assume the two priors are mutually absolutely
continuous. If the asserted positive likelihood lower bound fails, the
implementation reports the bound unavailable rather than applying it.
On two synthetic states, priors `(1/2,1/2)` and `(3/4,1/4)` with likelihood
`(1/2,1)` yield exact posteriors `(1/3,2/3)` and `(3/5,2/5)`, total
variation `4/15`, and the capped upper bound 1. Disjoint point-mass priors
give the vacuous bound 1; they are mutually singular despite each admitting
a density under the common counting measure.

For a finite synthetic accumulation-rate family, let the slow state have
rate `1/10` depth units per time unit and the fast state have rate `1`.
For a layer one depth unit below a fixed anchor, their modeled elapsed times
are 10 and 1 time units respectively. The named event is elapsed time at
least 5. Let the prior probability of the slow, low-rate-tail state vary
over `[1/10,9/10]`; the fast state has the remaining mass. If their fixed
likelihoods are `3/4` and `1/4`, the event posterior probability is
`3t/(1+2t)`. This function is monotone on the entire interval, so the sharp
range is `[1/4,27/28]`, crossing a one-half decision threshold. When the
event holds in both states, the range is exactly `[1,1]`. These are exact
rational controls, not a fitted accumulation prior or a Swedish onset claim.
The executable comparison refuses invalid prior weights and nonpositive
evidence. Infinite-dimensional tail families require separate integration
or certified bounds; the finite example does not qualify them.

These controls complement the joint-age and calibration questions in #2116
and #2604. A named calibration edition, dated controls, cross-core physical
identity, age covariance, measurement independence, prior family and source
permissions are required before applying the result to retained evidence.

The checked synthetic calculation can be reproduced from the installed
package without a source dataset:

```sh
python -m bijux_pollenomics.analysis.chronology.shared_calibration_report > artifacts/shared-calibration.json
```

Its source SHA-256 identifies the executed model file, not the source of a
calibration curve or permission to reuse dated evidence.
