# Synthetic chronology with positive increments

Let ordered depths be `d0 < ... < dn`, with age increasing in years BP as
depth increases. For jointly Gaussian log increments `Z`, define age at `di`
as `A0 + sum(exp(Zk), k < i)`. Each increment is strictly positive almost
surely. This is a model property; it does not establish that real sediment
accumulates continuously or excludes hiatuses.

For `E[Zi] = μi` and `Cov(Zi,Zj) = Cij`, the Gaussian exponential-moment
identity gives `mi = exp(μi + Cii/2)` and
`Cov(exp(Zi),exp(Zj)) = mi mj (exp(Cij) - 1)`. Consequently, if initial age
`A0` is independent of the increments, `Cov(Ai,Aj)` is `Var(A0)` plus the
double sum of the increment covariance over `k < i, l < j`, plus the two
appropriate sums of `Cov(A0, exp(Zk))`. When initial age and log increments
are jointly Gaussian, that cross covariance is `Cov(A0, Zk) mk`. A fixed
initial age has zero variance and zero cross covariance. Singular
positive-semidefinite joint covariance is admissible. The implementation
checks rational input covariance exactly and evaluates moments at 100-digit
decimal precision before conversion to floating point; the results are not
outward-rounded enclosures. It refuses outputs that lose positive increments
or positive cumulative variances at the returned precision.

For two increments with zero log means, unit log variances, and covariance
`1/2`, the expected increments are both `sqrt(e)`, each variance is
`e(e-1)`, and their covariance is `e(sqrt(e)-1)`. The final age variance is
therefore `2e(e-1) + 2e(sqrt(e)-1)` for a fixed initial age; omitting the
cross term understates it. With zero covariance the cross term is zero; with
unit covariance the increments are identical and the final variance is four
times either increment variance. These values can be reproduced with
`positive_increment_moments` and the accompanying tests.

| Log-increment covariance | Cross covariance | Final age variance, fixed `A0` |
| --- | --- | --- |
| 0 | 0 | `2e(e-1)` |
| 1/2 | `e(sqrt(e)-1)` | `2e(e-1) + 2e(sqrt(e)-1)` |
| 1 | `e(e-1)` | `4e(e-1)` |

No maintained Swedish age-depth model was qualified as this particular
Gaussian increment model in this analysis. A real application needs source
depth order, time origin and units, an admitted joint chronology and initial
age dependence; it cannot infer them from these synthetic controls.
