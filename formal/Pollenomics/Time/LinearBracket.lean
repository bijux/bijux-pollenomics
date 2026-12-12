import Lean

namespace Pollenomics

/-- Cross-multiplied linear interpolation for one already-decoded common scale. -/
def LinearBracketValid (lower upper point meanLower meanUpper meanOut sigmaLower sigmaUpper sigmaOut : Int) : Prop :=
  lower < upper ∧ lower ≤ point ∧ point ≤ upper ∧
  (upper - lower) * meanOut = (upper - point) * meanLower + (point - lower) * meanUpper ∧
  (upper - lower) * sigmaOut = (upper - point) * sigmaLower + (point - lower) * sigmaUpper

instance (l u x ml mu m sl su s : Int) : Decidable (LinearBracketValid l u x ml mu m sl su s) := by
  unfold LinearBracketValid
  infer_instance

def linearBracketCheck (l u x ml mu m sl su s : Int) : Bool :=
  decide (LinearBracketValid l u x ml mu m sl su s)

/-- Acceptance establishes ordering and both exact interpolation equations. -/
theorem linearBracketCheck_sound (l u x ml mu m sl su s : Int)
    (accepted : linearBracketCheck l u x ml mu m sl su s = true) :
    LinearBracketValid l u x ml mu m sl su s := by
  change decide (LinearBracketValid l u x ml mu m sl su s) = true at accepted
  exact of_decide_eq_true accepted

end Pollenomics
