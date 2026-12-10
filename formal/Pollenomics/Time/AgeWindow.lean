import Lean

namespace Pollenomics

/-- Compare an exact rational point with integer half-open window endpoints. -/
def pointCheck (numerator : Int) (denominator : Nat) (lower upper : Int)
    (selected : Bool) : Bool :=
  decide (0 < denominator ∧ lower < upper ∧
    selected = decide (lower * denominator ≤ numerator ∧ numerator < upper * denominator))

/-- Accepted point dispositions agree with exact half-open comparisons. -/
theorem pointCheck_sound (numerator : Int) (denominator : Nat) (lower upper : Int)
    (selected : Bool) (accepted : pointCheck numerator denominator lower upper selected = true) :
    0 < denominator ∧ lower < upper ∧
      (selected = true ↔ lower * denominator ≤ numerator ∧ numerator < upper * denominator) ∧
      (selected = false ↔ numerator < lower * denominator ∨ upper * denominator ≤ numerator) := by
  change decide (0 < denominator ∧ lower < upper ∧
    selected = decide (lower * denominator ≤ numerator ∧ numerator < upper * denominator)) = true at accepted
  obtain ⟨positive, ordered, selectedEqual⟩ := of_decide_eq_true accepted
  have inside : selected = true ↔ lower * denominator ≤ numerator ∧ numerator < upper * denominator := by
    rw [selectedEqual]
    simp
  have outside : selected = false ↔ numerator < lower * denominator ∨ upper * denominator ≤ numerator := by
    rw [selectedEqual]
    simp only [decide_eq_false_iff_not]
    constructor
    · intro notInside
      by_cases left : lower * denominator ≤ numerator
      · right
        exact Int.le_of_not_gt (fun right => notInside ⟨left, right⟩)
      · left
        exact Int.lt_of_not_ge left
    · rintro (left | right) ⟨insideLeft, insideRight⟩
      · exact Int.not_le_of_gt left insideLeft
      · exact Int.not_lt_of_ge right insideRight
  exact ⟨positive, ordered, inside, outside⟩

/-- A closed integer interval intersects a half-open integer window exactly here. -/
theorem interval_overlap_iff (young old lower upper : Int) (valid : young ≤ old)
    (window : lower < upper) :
    (young < upper ∧ lower ≤ old) ↔
      ∃ age : Int, young ≤ age ∧ age ≤ old ∧ lower ≤ age ∧ age < upper := by
  constructor
  · intro ⟨left, right⟩
    by_cases relation : young ≤ lower
    · exact ⟨lower, by omega, by omega, by omega, by omega⟩
    · exact ⟨young, by omega, by omega, by omega, by omega⟩
  · rintro ⟨age, a, b, c, d⟩
    constructor <;> omega

/-- A closed integer interval is entirely inside a half-open integer window exactly here. -/
theorem interval_contained_iff (young old lower upper : Int) (valid : young ≤ old) :
    (∀ age : Int, young ≤ age → age ≤ old → lower ≤ age ∧ age < upper) ↔
      lower ≤ young ∧ old < upper := by
  constructor
  · intro inside
    exact ⟨(inside young (by omega) valid).1, (inside old valid (by omega)).2⟩
  · rintro ⟨left, right⟩ age a b
    constructor <;> omega

end Pollenomics
