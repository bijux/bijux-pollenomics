import Lean

namespace Pollenomics

/-- Equality of ordered natural counts and their declared exact total. -/
def CountValid (source observed : List Nat) (total : Nat) : Prop :=
  source = observed ∧ source.sum = total ∧ observed.sum = total

/-- Check equality and the source sum using unbounded natural arithmetic. -/
def countCheck (source observed : List Nat) (total : Nat) : Bool :=
  decide (source = observed ∧ source.sum = total)

/-- Acceptance preserves both ordered lists and both natural-number sums. -/
theorem countCheck_sound (source observed : List Nat) (total : Nat)
    (accepted : countCheck source observed total = true) :
    CountValid source observed total := by
  change decide (source = observed ∧ source.sum = total) = true at accepted
  obtain ⟨equal, sum⟩ := of_decide_eq_true accepted
  exact ⟨equal, sum, equal ▸ sum⟩

end Pollenomics
