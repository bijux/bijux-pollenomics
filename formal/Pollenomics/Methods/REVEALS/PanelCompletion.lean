import Lean

namespace Pollenomics

/-- Increasing omitted weight strictly decreases a positive selected share.
The conclusion is the cross-product comparison for
`s / (s + smaller)` and `s / (s + larger)`. -/
theorem selectedShare_decreases_with_omitted_weight (s smaller larger : Nat)
    (positive : 0 < s) (increased : smaller < larger) :
    s * (s + smaller) < s * (s + larger) := by
  exact Nat.mul_lt_mul_of_pos_left (Nat.add_lt_add_left increased s) positive

end Pollenomics
