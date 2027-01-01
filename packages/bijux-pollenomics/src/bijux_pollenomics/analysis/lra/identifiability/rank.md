# Polynomial response rank and bounded fibers

For a real matrix A and target cᵀx, the target is constant on every
unrestricted fiber Ax=y exactly when ker A⊆ker cᵀ, equivalently when
rank(A)=rank([A;cᵀ]). Rational row elimination checks this condition for
explicit finite matrices. For a polynomial matrix in one parameter, rank is
characterized by its minors: a rank is at least r exactly when some r×r
minor is nonzero. This is a finite polynomial condition for the stated matrix;
no corresponding certificate is inferred from an arbitrary analytic family.

Take A(λ)=diag(1,λ) and c=(0,1). Its determinant λ is nonzero for generic
λ, while at λ=0 the observation identifies only the first coordinate. The
feasible cover points (1/2,0) and (1/2,1) both produce (1/2,0) at λ=0 but
have different target values. The matrix with rows (1,0),(2,0) is singular
for every λ and never identifies this target. At the same exceptional
parameter, c=(1,0) is still identifiable. Thus a rank change is a statement
about this response family, not an ecological event. Nor must the identifiable
parameter set be open: for A(λ)=(λ,1) and the same target x₂ it is exactly
{0}.

Bounds can remove an unrestricted null direction at an active boundary:
with A=(1,1), Ax=0 and x∈[0,1]², the only feasible x is (0,0), despite
unrestricted nonidentifiability of x₁. Conversely, the two box-feasible
witnesses above show that merely imposing cover bounds need not remove an
ambiguity. A maintained PPE or transport map with qualified parameter domain
and units has not been bound to this example; see #2550 and #2613.
