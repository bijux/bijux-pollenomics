import Lean

namespace Pollenomics

/-- Codes 0, 1 and 2 mean valid, zero positive mass and unsupported. -/
def LoveDrawAccountingValid (statuses : List Nat) (supported : Bool)
    (attempted valid zero nonfinite failed : Nat) : Prop :=
  (supported = true ∧ statuses.all (fun s => s == 0 || s == 1) = true ∧
    attempted = statuses.length ∧ valid = statuses.count 0 ∧ zero = statuses.count 1 ∧
    0 < valid ∧ nonfinite = 0 ∧ failed = zero ∧ attempted = valid + failed) ∨
  (supported = false ∧ statuses.all (fun s => s == 2) = true ∧
    attempted = 0 ∧ valid = 0 ∧ zero = 0 ∧ nonfinite = 0 ∧ failed = 0)

instance (statuses : List Nat) (supported : Bool) (attempted valid zero nonfinite failed : Nat) :
    Decidable (LoveDrawAccountingValid statuses supported attempted valid zero nonfinite failed) := by
  unfold LoveDrawAccountingValid
  infer_instance

def loveDrawAccountingCheck (statuses : List Nat) (supported : Bool)
    (attempted valid zero nonfinite failed : Nat) : Bool :=
  decide (LoveDrawAccountingValid statuses supported attempted valid zero nonfinite failed)

/-- Accepted successful accounting has the declared status partition. -/
theorem loveDrawAccountingCheck_sound (statuses : List Nat) (supported : Bool)
    (attempted valid zero nonfinite failed : Nat)
    (accepted : loveDrawAccountingCheck statuses supported attempted valid zero nonfinite failed = true) :
    LoveDrawAccountingValid statuses supported attempted valid zero nonfinite failed := by
  change decide (LoveDrawAccountingValid statuses supported attempted valid zero nonfinite failed) = true at accepted
  exact of_decide_eq_true accepted

end Pollenomics
