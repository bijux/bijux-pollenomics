# Shared PPE correlation certificates

The same uncertain PPE vector can affect several sites and age states. Choosing
one correlation matrix for each state is a different problem from choosing one
matrix for all states. The functions in
`bijux_pollenomics_dev.lra_validation.shared_ppe.correlation` accept named,
ordered standardized sensitivity vectors: each component is the sensitivity to
one PPE parameter multiplied by its declared standard deviation. State weights
are nonnegative and sum exactly to one. The caller owns the state, site, time,
parameter, scale and sensitivity identities and their scientific meaning. For
one shared PPE vector, each parameter's standard deviation and standardized
axis must have the same interpretation across every represented state; the
verifier does not infer or authenticate that relationship.

`weighted_variance_objective` constructs `W = sum_s p_s g_s g_s^T` and asks
for `trace(W R)` under one common correlation matrix R. In contrast,
`contrast_variance_objective` first forms `v = sum_s c_s g_s`, using one signed
coefficient for each named state, and constructs `W = v v^T`. This describes a
linearized contrast driven by one shared parameter vector; it is not the sum
of separate variances. The objective retains the sensitivities, weights and
state roster, and the verifier recomputes its coefficients from them.

For a caller-supplied objective, `verify_bounds` checks two feasible primal
correlation witnesses and two diagonal dual vectors. Each correlation must be
exactly symmetric, positive semidefinite and unit diagonal. For an upper dual
vector u it requires `diag(u) - W` to be PSD; for a lower dual vector l it
requires `W - diag(l)` to be PSD. The returned interval is `[sum(l), sum(u)]`;
the two witnessed primal values and both primal-to-dual gaps are retained.
The returned result also retains the objective, both correlation witnesses
and both dual vectors so the certificate can be inspected with its bounds.
A zero gap establishes attainment of that endpoint in this represented problem;
a positive gap is an explicit unresolved optimality gap, not an optimum. This
is a certificate verifier, not a numerical SDP solver.

`evaluate_joint_contrasts` takes multiple named contrast objectives over the
same ordered state, sensitivity and parameter roster. It returns their full
covariance under one supplied correlation matrix and their values under one
supplied dimensionless standardized PPE perturbation vector inside explicit
component bounds. The vector is not raw PPE units: each gradient already
includes its PPE standard deviation, and the correlation matrix is likewise
standardized. This is a joint
witness, not a simultaneous optimum: marginal extrema from different matrices
or vectors cannot be combined as if they were jointly attainable. The bounded
vector is a separate deterministic scenario; its inclusion in a probability
law with the supplied correlation has not been established.

The exact PSD test uses symmetric Schur complements. A negative pivot refuses
PSD. If a pivot is zero, PSD requires every remaining entry in that row to be
zero; otherwise it refuses. A positive pivot preserves PSD exactly when its
Schur complement is PSD. Repeating this argument gives an exact finite test,
including singular matrices. For PSD matrices A and R, `trace(A R) >= 0` by a
finite sum-of-squares factorization. Because `diag(R) = 1`, the two slack
conditions therefore imply `sum(l) <= trace(W R) <= sum(u)` for every admitted
shared correlation matrix, not just the supplied witnesses. This is a
mathematical argument for the implementation, not a machine-checked
Python-to-Lean refinement.

The controlled two-state example uses gradients `(1,1)` and `(1,-1)` with
equal weights. One shared matrix gives weighted variance exactly 2; allowing a
separate matrix per state gives the wider range 0 to 4. The same test verifies
attaining matrices and duals, and distinguishes that mean-variance objective
from the variance of a signed contrast. Another control invokes the maintained
Abborrtjärnen `window_moments` and its fixed-site covariance owner on synthetic
counts, then bounds an exact-rational representation of two returned gradients.
The existing population-moment consumer admits diagonal covariance only; this
control does not claim it ran a correlated population or that rounded gradient
values are exact derivatives of physical sources.

Inputs must be explicit integers or fractions, with up to eight parameters and
64 named states. Reduced input gradient, weight and primal entries are limited
to 64-bit numerators and denominators; intermediate coefficients and duals are
limited to 8,192 bits, with resource refusal rather than approximation. In
particular, not every represented binary64 value fits the input domain. The
retained private native age-state matrices are unavailable. These conditional
certificates do not authenticate ecological sources, establish a probability
law for PPE, assign a unique optimizer when gaps remain, or produce a
source-specific result.
