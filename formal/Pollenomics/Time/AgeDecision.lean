import Pollenomics.Time.AgeWindow

namespace Pollenomics.AgeDecision

/-- Distinguish accepted inside and outside dispositions from refusal. -/
inductive Decision where
  | selected | excluded | rejected
  deriving DecidableEq, Repr

/-- Classify a represented point without changing the existing predicate. -/
def evaluate (numerator : Int) (denominator : Nat) (lower upper : Int)
    (selected : Bool) : Decision :=
  if pointCheck numerator denominator lower upper selected then
    if selected then .selected else .excluded
  else .rejected

/-- An accepted selected branch is precisely inside the half-open window. -/
theorem selected_sound (numerator : Int) (denominator : Nat) (lower upper : Int) (selected : Bool)
    (accepted : evaluate numerator denominator lower upper selected = .selected) :
    0 < denominator ∧ lower < upper ∧ selected = true ∧
      lower * denominator ≤ numerator ∧ numerator < upper * denominator := by
  by_cases h : pointCheck numerator denominator lower upper selected = true
  · have valid := pointCheck_sound numerator denominator lower upper selected h
    have chosen : selected = true := by
      cases selected <;> simp [evaluate, h] at accepted ⊢
    exact ⟨valid.1, valid.2.1, chosen, valid.2.2.1.mp chosen⟩
  · simp [evaluate, h] at accepted

/-- An accepted excluded branch is precisely outside the half-open window. -/
theorem excluded_sound (numerator : Int) (denominator : Nat) (lower upper : Int) (selected : Bool)
    (accepted : evaluate numerator denominator lower upper selected = .excluded) :
    0 < denominator ∧ lower < upper ∧ selected = false ∧
      (numerator < lower * denominator ∨ upper * denominator ≤ numerator) := by
  by_cases h : pointCheck numerator denominator lower upper selected = true
  · have valid := pointCheck_sound numerator denominator lower upper selected h
    have chosen : selected = false := by
      cases selected <;> simp [evaluate, h] at accepted ⊢
    exact ⟨valid.1, valid.2.1, chosen, valid.2.2.2.mp chosen⟩
  · simp [evaluate, h] at accepted

/-- Refusal is distinct from an accepted outside-window decision. -/
theorem rejected_iff (numerator : Int) (denominator : Nat) (lower upper : Int) (selected : Bool) :
    evaluate numerator denominator lower upper selected = .rejected ↔
      pointCheck numerator denominator lower upper selected = false := by
  cases h : pointCheck numerator denominator lower upper selected <;>
    cases selected <;> simp [evaluate, h]

end Pollenomics.AgeDecision
