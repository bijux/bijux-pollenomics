import Lean

namespace Pollenomics

/-- The observed decision matches a strict comparison of two nonnegative rationals. -/
def LoveRingGateValid (inner_num inner_den threshold_num threshold_den : Nat)
    (observed : Bool) : Prop :=
  0 < inner_den ∧ 0 < threshold_den ∧
    (observed = true ↔ threshold_num * inner_den < inner_num * threshold_den)

instance (inner_num inner_den threshold_num threshold_den : Nat) (observed : Bool) :
    Decidable (LoveRingGateValid inner_num inner_den threshold_num threshold_den observed) := by
  unfold LoveRingGateValid
  infer_instance

def loveRingGateCheck (inner_num inner_den threshold_num threshold_den : Nat)
    (observed : Bool) : Bool :=
  decide (LoveRingGateValid inner_num inner_den threshold_num threshold_den observed)

/-- Accepted flags coincide with the stated strict rational comparison. -/
theorem loveRingGateCheck_sound (inner_num inner_den threshold_num threshold_den : Nat)
    (observed : Bool)
    (accepted : loveRingGateCheck inner_num inner_den threshold_num threshold_den observed = true) :
    LoveRingGateValid inner_num inner_den threshold_num threshold_den observed := by
  change decide (LoveRingGateValid inner_num inner_den threshold_num threshold_den observed) = true at accepted
  exact of_decide_eq_true accepted

end Pollenomics
