import Lean

namespace Pollenomics

/-- Two exact shares represented by natural numerators and a shared denominator. -/
def NormalizationValid (a b total scale : Nat) : Prop :=
  total = a + b ∧ 0 < total ∧ 0 < scale ∧
    a ≤ total ∧ b ≤ total ∧ b + a = total ∧
    (scale * a) * total = a * (scale * total) ∧
    (scale * b) * total = b * (scale * total)

/-- Admit exactly a positive two-weight denominator and positive common scale. -/
def normalizationCheck (a b total scale : Nat) : Bool :=
  decide (total = a + b ∧ 0 < total ∧ 0 < scale)

/-- Accepted shares close exactly and retain their ratios under a common scale. -/
theorem normalizationCheck_sound (a b total scale : Nat)
    (accepted : normalizationCheck a b total scale = true) :
    NormalizationValid a b total scale := by
  change decide (total = a + b ∧ 0 < total ∧ 0 < scale) = true at accepted
  obtain ⟨sum, positive, scalePositive⟩ := of_decide_eq_true accepted
  have firstBound : a ≤ total := by omega
  have secondBound : b ≤ total := by omega
  have swapped : b + a = total := by omega
  have firstScaled : (scale * a) * total = a * (scale * total) := by
    simp [Nat.mul_assoc, Nat.mul_comm, Nat.mul_left_comm]
  have secondScaled : (scale * b) * total = b * (scale * total) := by
    simp [Nat.mul_assoc, Nat.mul_comm, Nat.mul_left_comm]
  exact ⟨sum, positive, scalePositive, firstBound, secondBound, swapped,
    firstScaled, secondScaled⟩

/-- Exchanging both taxon positions preserves admission. -/
theorem normalizationCheck_swapped (a b total scale : Nat)
    (accepted : normalizationCheck a b total scale = true) :
    normalizationCheck b a total scale = true := by
  unfold normalizationCheck at accepted ⊢
  simpa [Nat.add_comm] using accepted

end Pollenomics
