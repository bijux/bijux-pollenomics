import Lean

namespace Pollenomics

/-- A signed LOVE result with rational local weight and regional correction. -/
def loveEquationCheck (weight total regionSum correction regionDen result resultDen : Int) : Bool :=
  decide (0 ≤ weight ∧ weight ≤ total ∧ 0 < total ∧ 0 < regionDen ∧ 0 < resultDen ∧
    result * (total * regionDen) =
      resultDen * (weight * (regionDen + regionSum) - correction * total))

/-- Acceptance preserves the expanded local, regional-sum and correction terms. -/
theorem loveEquationCheck_sound (weight total regionSum correction regionDen result resultDen : Int)
    (accepted : loveEquationCheck weight total regionSum correction regionDen result resultDen = true) :
    0 ≤ weight ∧ weight ≤ total ∧ 0 < total ∧ 0 < regionDen ∧ 0 < resultDen ∧
      result * (total * regionDen) =
        resultDen * (weight * regionDen + weight * regionSum - correction * total) := by
  change decide (0 ≤ weight ∧ weight ≤ total ∧ 0 < total ∧ 0 < regionDen ∧ 0 < resultDen ∧
    result * (total * regionDen) =
      resultDen * (weight * (regionDen + regionSum) - correction * total)) = true at accepted
  obtain ⟨nonnegative, bounded, positiveTotal, positiveRegion, positiveResult, equation⟩ :=
    of_decide_eq_true accepted
  exact ⟨nonnegative, bounded, positiveTotal, positiveRegion, positiveResult,
    by simpa only [Int.mul_add] using equation⟩

end Pollenomics
