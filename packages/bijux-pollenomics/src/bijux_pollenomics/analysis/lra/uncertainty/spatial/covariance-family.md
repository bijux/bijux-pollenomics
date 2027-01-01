# Spatial covariance and a fitted Gaussian estimate

Take a fixed national mask of two equal positive-area cells, equal area weights w=(1/2,1/2), and centered cover error with covariance Σ(ρ)=[[1,ρ],[ρ,1]], ρ∈[−1,1]. This compact family is positive semidefinite exactly on that interval. The unconditional national-mean error variance is wᵀΣw=(1+ρ)/2. It ranges sharply from 0 to 1, attained by ρ=−1 and ρ=1; ρ=0 gives 1/2. Thus the extrema have explicit primal witnesses and a direct global algebraic certificate, rather than relying on an SDP solver. The endpoint covariances are singular but valid. Values outside [−1,1] are refused. This is a probabilistic variance under the assumed law, not a deterministic bound on a historical cover map.

Equivalently, on Ω=[0,1] with equal-area cells [0,1/2) and [1/2,1], define a piecewise-constant covariance kernel C(x,y)=Σᵢⱼ on the corresponding cell pair. A finite-second-moment field and Fubini give Var(|Ω|⁻¹∫Ω X)=|Ω|⁻²∫Ω∫Ω C(x,y)dxdy=(1+ρ)/2. This finite nonstationary kernel family has an exact enclosure [0,1]; at ρ=1 the shared error is constant across cells. A covariance kernel violating the positive-semidefinite restriction is not admitted.

For a distinct synthetic Gaussian observation experiment, fit a prior C₀=I and noise variance 1, observe Y=X₁+e, and target Q=(X₁+X₂)/2. The fitted posterior mean is Y/4 and its reported conditional variance is 3/8. If the true covariance is Σ(ρ), independent true noise has variance t≥0, and true means are zero, the frequentist MSE of this fixed estimator is (5+t+4ρ)/16. Under the fitted law (ρ=0,t=1), MSE equals 3/8; with ρ=1,t=1 it is 5/8, so the fitted variance understates actual MSE. Different t represents a distinct noise misspecification. These unconditional MSEs are not posterior variances under the true model and do not establish coverage.

| Joint ρ | national-mean variance | fitted-estimator MSE, t=1 |
| ---: | ---: | ---: |
| −1 | 0 | 1/8 |
| 0 | 1/2 | 3/8 |
| 1 | 1 | 5/8 |

The [support map](covariance-support.svg) shows the two-cell synthetic mask; regenerate it with `PYTHONPATH=packages/bijux-pollenomics/src python -c "from bijux_pollenomics.analysis.lra.uncertainty.spatial.covariance_family import support_svg; print(support_svg())"`. Source-qualified Swedish masks, area weights, covariance and sampling/conditioning assumptions remain unavailable; neither geographic proximity nor this calculation establishes them. The example informs #2134, #2633 and #2670 without asserting historical covariance.
