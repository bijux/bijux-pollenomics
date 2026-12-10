import Lean

namespace Pollenomics

/-- Exact correction from nonnegative regional and local kernel products. -/
def regionalCorrectionCheck (terms : List Nat) (numerator denominator result resultDen : Nat) : Bool :=
  decide (terms ≠ [] ∧ denominator = terms.sum ∧ 0 < denominator ∧ 0 < resultDen ∧
    result * denominator = numerator * resultDen)

/-- Accepted ratios use the sum of the supplied local terms as denominator. -/
theorem regionalCorrectionCheck_sound (terms : List Nat)
    (numerator denominator result resultDen : Nat)
    (accepted : regionalCorrectionCheck terms numerator denominator result resultDen = true) :
    terms ≠ [] ∧ denominator = terms.sum ∧ 0 < denominator ∧ 0 < resultDen ∧
      result * denominator = numerator * resultDen := by
  exact of_decide_eq_true accepted

end Pollenomics
