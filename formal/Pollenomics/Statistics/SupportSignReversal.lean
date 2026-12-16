import Lean

namespace Pollenomics.SupportSignReversal

/-- Four represented means on one positive common denominator. -/
structure Comparison where
  denominator : Nat
  older : Int
  olderShared : Int
  youngerShared : Int
  younger : Int
  net : Int
  matched : Int
  support : Int
  reversed : Bool
  deriving Lean.FromJson

/-- Check the exact telescoping terms and the represented sign-reversal flag. -/
def valid (r : Comparison) : Prop :=
  0 < r.denominator ∧ r.net = r.younger - r.older ∧
  r.matched = r.youngerShared - r.olderShared ∧
  r.support = (r.olderShared - r.older) + (r.younger - r.youngerShared) ∧
  (r.reversed = true ↔ (r.matched > 0 ∧ r.net < 0) ∨ (r.matched < 0 ∧ r.net > 0))

instance (r : Comparison) : Decidable (valid r) := by unfold valid; infer_instance

def check (rows : List Comparison) : Bool :=
  decide (rows ≠ []) && rows.all (fun row => decide (valid row))

/-- For an admitted row, strict opposite signs are exactly the relevant support
    contribution exceeding the matched change in the opposite direction. -/
theorem check_sound (rows : List Comparison) (row : Comparison)
    (accepted : check rows = true) (member : row ∈ rows) :
    0 < row.denominator ∧
    row.net = row.matched + row.support ∧
    (row.reversed = true ↔
      (row.matched > 0 ∧ row.support < -row.matched) ∨
      (row.matched < 0 ∧ row.support > -row.matched)) := by
  simp only [check, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have checked := accepted.2
  have h : valid row := of_decide_eq_true ((List.all_eq_true.mp checked) row member)
  obtain ⟨positive, net, matched, support, reversal⟩ := h
  have identity : row.net = row.matched + row.support := by omega
  refine ⟨positive, identity, ?_⟩
  constructor
  · intro yes
    rcases reversal.mp yes with first | second
    · left; exact ⟨first.1, by omega⟩
    · right; exact ⟨second.1, by omega⟩
  · intro conditions
    apply reversal.mpr
    rcases conditions with first | second
    · left; exact ⟨first.1, by omega⟩
    · right; exact ⟨second.1, by omega⟩

end Pollenomics.SupportSignReversal
