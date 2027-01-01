# Change over one fixed land frame

Each cell has a fixed nonnegative area weight and separate older and younger
cover constraints. Older-only and younger-only support use a fully unconstrained
[0,1] interval in the unsupported period. A candidate supplies one complete
joint history across all cells and periods. The finite control retains only
candidates satisfying all supplied intervals, then returns the exact area-weighted
change extrema and their attaining identities. Bounds are sharp only over the
explicitly supplied candidate family; they do not certify the full continuous
feasible set. No feasible candidates is a conflict under this family, while a
nonempty interval crossing zero leaves direction unresolved.

The candidate roster must already reflect any cross-period or spatial coupling.
This control does not infer missing areas from represented-site means or assume
that independently chosen marginal completions are jointly admissible. A
qualified national land mask, source values, uncertainty and a complete or
certified feasible family remain necessary for Sweden-wide conclusions.
