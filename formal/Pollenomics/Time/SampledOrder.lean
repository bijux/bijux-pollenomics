import Lean

namespace Pollenomics

/-- Compare two source points represented on a shared positive denominator. -/
def sampledOrderCheck (depthA depthB ageA ageB : Int) (denominator : Nat)
    (relation : Nat) : Bool :=
  decide (0 < denominator ∧ depthA < depthB ∧
    relation = (if ageA < ageB then 0 else if ageA = ageB then 1 else 2))

/-- Acceptance establishes the exact represented depth and age comparisons. -/
theorem sampledOrderCheck_sound (depthA depthB ageA ageB : Int) (denominator relation : Nat)
    (accepted : sampledOrderCheck depthA depthB ageA ageB denominator relation = true) :
    0 < denominator ∧ depthA < depthB ∧
      relation = (if ageA < ageB then 0 else if ageA = ageB then 1 else 2) := by
  exact of_decide_eq_true accepted

end Pollenomics
