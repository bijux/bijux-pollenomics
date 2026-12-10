import Pollenomics.Time.AgeWindow

open Pollenomics

example (n : Int) (d : Nat) (lo hi : Int) (selected : Bool)
    (accepted : pointCheck n d lo hi selected = true) :
    0 < d ∧ lo < hi ∧
      (selected = true ↔ lo * d ≤ n ∧ n < hi * d) ∧
      (selected = false ↔ n < lo * d ∨ hi * d ≤ n) := by
  exact pointCheck_sound n d lo hi selected accepted

example : pointCheck 2700 1 2700 3200 true = true := by decide
example : pointCheck 3200 1 2700 3200 false = true := by decide
example : pointCheck 3200 1 2700 3200 true = false := by decide
example : pointCheck 2700 0 2700 3200 true = false := by decide
example : pointCheck 2700 1 3200 2700 true = false := by decide

#print axioms Pollenomics.pointCheck_sound

-- Synthetic closed intervals only; source samples do not supply these bounds.
example : ((2699 : Int) < 3200 ∧ (2700 : Int) ≤ 2700) ↔
    ∃ age : Int, 2699 ≤ age ∧ age ≤ 2700 ∧ 2700 ≤ age ∧ age < 3200 := by
  exact interval_overlap_iff 2699 2700 2700 3200 (by decide) (by decide)
example : ((3200 : Int) < 3200 ∧ (2700 : Int) ≤ 3200) ↔
    ∃ age : Int, 3200 ≤ age ∧ age ≤ 3200 ∧ 2700 ≤ age ∧ age < 3200 := by
  exact interval_overlap_iff 3200 3200 2700 3200 (by decide) (by decide)
example : (∀ age : Int, 2700 ≤ age → age ≤ 2700 → 2700 ≤ age ∧ age < 3200) ↔
    2700 ≤ (2700 : Int) ∧ (2700 : Int) < 3200 := by
  exact interval_contained_iff 2700 2700 2700 3200 (by decide)
example : ¬ ((3201 : Int) ≤ 3200) := by decide
