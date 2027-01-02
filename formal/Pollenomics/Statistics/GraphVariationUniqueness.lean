import Std

/-! A finite integer-scaled certificate for the nonnegative-loss argument. -/
namespace Pollenomics.Statistics.GraphVariationUniqueness

/-- If two nonnegative objective contributions sum to zero, and their zero
conditions imply the response and edge equalities, the cell values agree and
have the prescribed sum. The hypotheses must be established for the actual
loss and penalty; this theorem does not qualify a LOVE implementation. -/
theorem unique_zero (a b target loss variation : Int)
    (hl : 0 ≤ loss) (hv : 0 ≤ variation)
    (ho : loss + variation = 0)
    (hresponse : loss = 0 → a + b = target)
    (hedge : variation = 0 → a = b) :
    a = b ∧ 2 * a = target := by
  have hl' : loss ≤ 0 := by
    simpa [ho] using (Int.le_add_of_nonneg_right hv : loss ≤ loss + variation)
  have hv' : variation ≤ 0 := by
    simpa [ho] using (Int.le_add_of_nonneg_left hl : variation ≤ loss + variation)
  have hz : loss = 0 ∧ variation = 0 :=
    ⟨Int.le_antisymm hl' hl, Int.le_antisymm hv' hv⟩
  have h1 := hresponse hz.1
  have h2 := hedge hz.2
  constructor
  · exact h2
  · rw [← h2] at h1
    simpa [Int.two_mul] using h1

end Pollenomics.Statistics.GraphVariationUniqueness
