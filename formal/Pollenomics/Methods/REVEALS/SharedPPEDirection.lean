import Lean

namespace Pollenomics

/-- Cross multiplication cancels the common first-term product. -/
theorem twoTaxonShareDirection (a b c d : Nat) :
    a * (c + d) < c * (a + b) ↔ a * d < c * b := by
  simp only [Nat.mul_add]
  rw [Nat.mul_comm c a]
  exact Nat.add_lt_add_iff_left

private theorem positiveScaleDirection (x y scale : Nat) (positive : 0 < scale) :
    scale * x < scale * y ↔ x < y := by
  constructor
  · intro h
    by_cases smaller : x < y
    · exact smaller
    · have ordering : y ≤ x := Nat.le_of_not_gt smaller
      have reversed : scale * y ≤ scale * x := Nat.mul_le_mul_left scale ordering
      exact False.elim (Nat.not_lt_of_ge reversed h)
  · intro h
    exact Nat.mul_lt_mul_of_pos_left h positive

/-- Shared strictly positive response factors cannot change the comparison. -/
theorem sharedPPEDirection (a b c d focalPPE otherPPE : Nat)
    (focalPositive : 0 < focalPPE) (otherPositive : 0 < otherPPE) :
    (a * otherPPE) * (c * otherPPE + d * focalPPE) <
      (c * otherPPE) * (a * otherPPE + b * focalPPE) ↔ a * d < c * b := by
  rw [twoTaxonShareDirection (a * otherPPE) (b * focalPPE)
    (c * otherPPE) (d * focalPPE)]
  have first : (a * otherPPE) * (d * focalPPE) =
      (otherPPE * focalPPE) * (a * d) := by
    simp [Nat.mul_comm, Nat.mul_left_comm]
  have second : (c * otherPPE) * (b * focalPPE) =
      (otherPPE * focalPPE) * (c * b) := by
    simp [Nat.mul_comm, Nat.mul_left_comm]
  rw [first, second]
  exact positiveScaleDirection _ _ _ (Nat.mul_pos otherPositive focalPositive)

end Pollenomics
