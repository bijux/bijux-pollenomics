import Pollenomics.Time.AgeWindow

namespace Pollenomics

/-- Check closed rational bounds against a half-open integer window after scaling. -/
def marginalWindowCheck (young old : Int) (denominator : Nat) (lower upper : Int)
    (overlap : Bool) : Bool :=
  decide (0 < denominator ∧ young ≤ old ∧ lower < upper ∧
    overlap = decide (young < upper * denominator ∧ lower * denominator ≤ old))

/-- An accepted result states exact overlap for the supplied represented bounds. -/
theorem marginalWindowCheck_sound (young old : Int) (denominator : Nat)
    (lower upper : Int) (overlap : Bool)
    (accepted : marginalWindowCheck young old denominator lower upper overlap = true) :
    0 < denominator ∧ young ≤ old ∧ lower < upper ∧
      (overlap = true ↔ young < upper * denominator ∧ lower * denominator ≤ old) := by
  change decide (0 < denominator ∧ young ≤ old ∧ lower < upper ∧
    overlap = decide (young < upper * denominator ∧ lower * denominator ≤ old)) = true at accepted
  obtain ⟨positive, ordered, window, selected⟩ := of_decide_eq_true accepted
  refine ⟨positive, ordered, window, ?_⟩
  rw [selected]
  simp

end Pollenomics
