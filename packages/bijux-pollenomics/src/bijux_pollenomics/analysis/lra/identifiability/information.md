# Efficient score with a nuisance direction

For a dominated differentiable-in-quadratic-mean model at a regular interior
parameter, put centered square-integrable scores in the Hilbert space L²(P).
Let s be the scalar target score and let N be the closed linear span of the
nuisance scores. The efficient score is s−Π_N s; its squared norm is the
efficient information. A regular local asymptotic variance bound is its
reciprocal when that norm is strictly positive and the usual local asymptotic
regularity and estimator assumptions hold. It is not a finite-sample
confidence interval. A zero norm leaves this regular bound unavailable; a
boundary parameter or an unidentified target needs separate analysis.

In the exact synthetic Gaussian submodel, independent standard normal errors
satisfy Y₁=θ+η+e₁ and Y₂=η+e₂, with unrestricted θ,η∈ℝ. The target score
is e₁, the nuisance score is e₁+e₂, and their information matrix is
`[[1,1],[1,2]]`. Projection gives `(e₁−e₂)/2`, orthogonal to the nuisance
score, with efficient information `1−1²/2=1/2` and inverse bound 2 per
independent two-component observation. If only Y₁ is observed, the information
matrix is `[[1,1],[1,1]]`; θ and η shift together and efficient information is
zero. `efficient_information` checks a rational positive-semidefinite matrix
and computes its Schur complement, refusing a zero nuisance denominator;
`information_bound` refuses zero information.

This finite calculation supplies no qualified pollen observation model,
calibrated covariance, sampling independence or Swedish precision estimate.
The nuisance, count and national-coverage assumptions remain separate from
#2542, #2622 and #2646.
