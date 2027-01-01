# Exhaustive branch lower certificates

Consider an explicitly enumerated nonempty family of discrete branches. Each
branch has a compact closed rational parameter interval, a squared affine
objective and closed affine observation constraints. For each branch, the
certificate partitions its entire parameter interval into adjacent closed
cells. The checker refuses missing branches, duplicated branch identities,
gaps, out-of-domain cells, malformed coefficients and unsupported claims.

For an active cell, the exact image of the squared-affine term is enclosed by
the image of its affine factor; the minimum square on that interval is a sound
lower bound even when observation constraints further restrict the cell. A
claimed lower bound must be nonnegative and no greater than that value. A cell
may instead carry one observation constraint whose exact affine image is
disjoint from its allowed interval: this is a directly checkable infeasibility
witness. If every cell is excluded, the branch is infeasible under this model.
Otherwise its minimum active cell bound is valid but may refer to an empty
unresolved set. An unresolved cell is never labeled infeasible merely because
a solver failed to find a witness. The smallest active bound across all
branches bounds the global objective from below when any feasible state exists.

For the synthetic domain [0,1], one branch has objective x² and another
(x−2)². Their exact lower bounds are 0 and 1, attained at x=0 and x=1. A
third branch requires x∈[2,3] and is excluded on the whole domain. The tests
check all branches, a missing nonempty branch, corrupted domain coverage,
unsupported exclusion, excessive lower bound and jointly inconsistent
constraints that this elementary single-constraint witness leaves unresolved.
Dates, branch names and observations in this example are mathematical inputs,
not qualified chronology or physical identity evidence.

The checker terminates because the supplied branch and partition lists are
finite. A separate interval subdivision search can terminate with a desired
decision only under additional assumptions, such as a positive separation margin
and an enclosure scheme converging uniformly; arbitrary nonlinear models or
boundary-touching infeasibility are not promised finite certificates. A real
application requires an exhaustive source-qualified branch roster, continuous
domains, jointly valid observation relations and sound interval extensions.
