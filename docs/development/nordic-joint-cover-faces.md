# Conditional joint-cover optimizer faces

For identified modeled cells, let `x_i` and `y_i` be the two nonnegative
shortfalls from the source panel's respective open-land and agriculture maxima.
The maintained consumer minimizes `max(sum(w_i*x_i), sum(w_i*y_i))` over one
shared nonnegative weight vector summing to one. Its exact certificate gives an
attained optimum `t` and a dual `lambda` in `[0,1]` satisfying
`lambda*x_i + (1-lambda)*y_i >= t` for every cell.

A mixture is optimal exactly when it is a valid simplex weight vector, both
weighted shortfalls are at most `t`, and every positive-weight cell is
dual-tight. Necessity follows because the average of the dual expressions is
at least `t` yet cannot exceed `lambda*t+(1-lambda)*t=t`. Sufficiency follows
from the same equalities and the existing dual lower bound. The two primal
inequalities are both necessary: dual tightness by itself does not make a
mixture feasible. Complementary slackness also forces the first shortfall to
equal `t` when `lambda>0`, and the second when `lambda<1`. A zero multiplier
imposes no corresponding equality. Alternate valid dual certificates may have
different tight cells but describe the same optimum face.

The face is the simplex intersected with two closed halfspaces. If a vertex has
`k` positive weights, its positive simplex coordinates have dimension `k-1`;
at most two independent deficit boundaries can be active there. Thus a vertex
has support at most three. The implementation enumerates pure vertices,
two-cell intersections with either boundary and nonsingular three-cell
intersections with both boundaries, then checks every candidate using the
maintained exact primal/dual validator. Degenerate constraints and duplicate
columns may produce repeated candidates, which are deduplicated. A single vertex means unique weights. The intersection
of vertex supports gives the required cells and their union gives the possible
cells; support is unique exactly when these sets agree. This argument
establishes the mathematical vertex characterization; it is not a Lean proof
of the Python enumerator.

A separate scenario imposes caller-declared closed lower and upper bounds on
source-cell weights. It enumerates exact vertices of the corresponding linear
program, retains the original complete source panel when computing maxima, and
returns an attaining witness. It accepts at most 32 represented cells and at
most four with nonzero permitted weight. The declared bounds may be infeasible;
no spatial preference or sampled land-cover distribution is inferred.

For a different scenario, suppose each cell's two coordinates change by at
most `epsilon`, while identity, the nonempty feasible weight set, and the
valid source domain remain fixed. Each marginal maximum changes by at most
`epsilon`, hence every shortfall changes by at most `2*epsilon`. For any fixed
weight vector its maximum shortfall changes by at most that amount. Taking the
minimum over the same nonempty weight set preserves the bound in both
directions. The reported interval is clipped to `[0,100]`; it is a bound, not
a claim that either endpoint is attainable. It applies to both the unrestricted
and declared fixed-box optimum. It is a hypothetical input envelope, not a
standard error, source accuracy assessment or empirical uncertainty law.

`analyze_source` calls the maintained hash-pinned source reader, binds the full
selected country/time panel and exact cell identities to both witnesses, and
reports the declared box and envelope separately. The source reader's identity
checks do not establish that the reconstructed cells, taxonomic meanings or
spatial weights are scientifically correct. Hypothetical mixtures must not be
reported as observed country means. Source-value rights and other assumptions
of the existing modeled-cell account remain in force.
