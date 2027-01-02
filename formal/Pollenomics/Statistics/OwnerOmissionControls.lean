import Std

/-! Exact finite-word counting controls for a synthetic bootstrap. -/
namespace Pollenomics.OwnerOmissionControls

theorem omission_recurrence (m n : Nat) :
    (m - 1) ^ (n + 1) = (m - 1) ^ n * (m - 1) := by
  simp [Nat.pow_succ]

example : 5 ^ 6 = 15625 := by decide
example : 6 ^ 6 = 46656 := by decide

end Pollenomics.OwnerOmissionControls
