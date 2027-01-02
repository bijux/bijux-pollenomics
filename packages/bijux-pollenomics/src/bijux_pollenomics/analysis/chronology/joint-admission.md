# Joint chronology admission

For one declared joint probability law P on paired age realizations, let A be
the admissible ordering `younger_BP ≤ older_BP` and E a specified event about
the younger age. If `P(A)>0`, `P(E|A)=P(E∩A)/P(A)`. This equals `P(E)` if
and only if `P(E∩A)=P(E)P(A)`, the independence condition for these two
events. No such conclusion follows from independent age marginals alone.

As an exact synthetic control, assign probability 1/4 to each joint pair in
`{0,1}×{0,1}`. The two ages are initially independent and fair. Ordering
excludes (1,0), leaving probability 3/4; for event `younger_BP=1`, the
unconditioned probability is 1/2 while the joint-conditioned probability is
1/3. Restricting each marginal separately to its projected admissible support
leaves both supports {0,1} and the younger marginal at 1/2; it does not
implement the joint ordering constraint. The implementation retains draw
identities and excluded mass, refuses zero-probability admission, and requires
an exactly normalized law. Permuting the complete pairs leaves the probability
unchanged. A roster of feasible but unweighted chronology scenarios is not a
probability law and must be reported separately rather than assigned equal mass.

This control advances #2134's joint-admission obligation. It does not supply a
Swedish source chronology, estimate a posterior law, prove date independence,
or authenticate declared draw IDs. A calibrated application requires the
actual age conventions, source ownership and complete joint admission rule.
