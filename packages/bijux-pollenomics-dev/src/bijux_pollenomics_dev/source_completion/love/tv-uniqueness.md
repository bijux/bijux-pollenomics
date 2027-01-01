# Conditional graph-variation inverse

This synthetic construction is not a maintained LOVE objective, a pollen
estimate, or evidence that any vegetation state is identified. Covers and the
observation are dimensionless; the squared-residual weight is one and the
positive penalty weight is in the same objective units. Each two-category
cell has covers `(x, 1-x)` with `x` in `[0,1]`. The two cell covers form the
compact convex square `C=[0,1]^2`. The linear response is `A(x)=x1+x2`,
observed at `y=1`. With a single undirected edge, `TV(x)=|x1-x2|`; an absent
edge represents disconnected cells. No values outside the two cells or
unmentioned boundary edges are assumed. The objective is continuous, hence
attains its minimum on `C`; no unbounded-domain existence claim follows.

For an arbitrary finite graph and affine forward response with squared loss,
if two distinct feasible points minimize a convex objective, strict convexity
of squared loss in the response requires their `A` images to be equal. The
edgewise absolute values must also attain equality along their connecting
segment. Conversely, if an admitted minimizer has a distinct feasible point
with equal response, equal objective, and equality in each edgewise penalty
along the segment, the minimizer is not unique. Thus excluding such a pair is
necessary and sufficient once existence and an actual minimizer are known;
convexity alone supplies neither uniqueness nor ecological identification.

Here `A(1,0)=A(0,1)=A(1/2,1/2)=1`, and `(1,-1)` is a nonzero null direction.
Without the edge, every feasible `x1+x2=1` minimizes the objective at zero.
With the edge and any `lambda>0`, both summands are nonnegative; equality to
zero forces `x1+x2=1` and `x1=x2`, so `(1/2,1/2)` is the unique **global**
minimizer. The two endpoint objectives equal `lambda`. This is an exact
certificate on the entire continuous square, not numerical convergence, and
shows selection by the penalty among observationally identical states.

For a separate anchored control, one cell `x` is connected to a fixed zero
boundary; `C=[0,1]`, `A(x)=x` and `J=(x-y)^2+lambda*x`. Completing the square
gives `x*=clip(y-lambda/2,0,1)`. For every `x` in `C`, the exact constrained
optimality inequality yields `J(x)-J(x*) >= (x-x*)^2`. The data score is
`2(x-y)` and curvature 2; the penalty score is `lambda` on the feasible
interval and its curvature is zero. At `y=1/2, lambda=1/2`, the unpenalized
solution is `1/2`, the penalized solution is `1/4`, and the scientific contrast
`x` is displaced by `1/4`. In general its displacement from the unpenalized
solution set is at most `lambda/2`, by nonexpansiveness of clipping. For a
fixed lambda and domain, `|x*(y)-x*(y')| <= |y-y'|`; this is a conditional
strong-convexity stability bound under absolute observation perturbation.
Neither bound is an estimate of model misspecification or actual cover error.

The Lean theorem `GraphVariationUniqueness.unique_zero` checks the abstract
nonnegative-objective implication for integer-scaled quantities, conditional
on its response and edge zero hypotheses. Those hypotheses and the real-domain
completion-of-squares argument are established separately above.

The exact rational controls check endpoint objectives, positive tuning,
interior and boundary solutions, and constrained square certificates. The
algebra above establishes the continuous-domain claims; the tests are not a
floating-point optimization proof. Issue #2565 concerns a more general
strong-convexity and constrained-residual contract; #2616 concerns width of
feasible-set enclosures, which this penalty-selected point does not determine.
The maintained `reconstruction/analytical.py` and `reconstruction/optimized.py`
were inspected. The optimized objective is log-Euclidean rather than the graph
penalty above; the analytical route is a separate reconstruction. No claim is
made that their operators satisfy this toy model's assumptions.
