import Pollenomics.AgeWindow

open Pollenomics

theorem ageDecisionDiagnostic (n : Int) (d : Nat) (lo hi : Int) (selected : Bool)
    (h : decide (0 < d ∧ lo < hi ∧ selected = decide (lo * d ≤ n ∧ n < hi * d)) = true) :
    0 < d ∧ lo < hi ∧ selected = decide (lo * d ≤ n ∧ n < hi * d) := by
  exact of_decide_eq_true h

theorem ageInsideDiagnostic (n : Int) (d : Nat) (lo hi : Int) (selected : Bool)
    (h : selected = decide (lo * d ≤ n ∧ n < hi * d)) :
    (selected = true ↔ lo * d ≤ n ∧ n < hi * d) := by
  rw [h]
  simp

theorem ageOutsideDiagnostic (n : Int) (d : Nat) (lo hi : Int) (selected : Bool)
    (h : selected = decide (lo * d ≤ n ∧ n < hi * d)) :
    (selected = false ↔ n < lo * d ∨ hi * d ≤ n) := by
  rw [h]
  simp only [decide_eq_false_iff_not]
  constructor
  · intro notInside
    by_cases left : lo * d ≤ n
    · right
      exact Int.le_of_not_gt (fun right => notInside ⟨left, right⟩)
    · left
      exact Int.lt_of_not_ge left
  · rintro (left | right) ⟨insideLeft, insideRight⟩
    · exact Int.not_le_of_gt left insideLeft
    · exact Int.not_lt_of_ge right insideRight

#print axioms ageDecisionDiagnostic
#print axioms ageInsideDiagnostic
#print axioms ageOutsideDiagnostic
#print axioms Pollenomics.interval_overlap_iff
#print axioms Pollenomics.interval_contained_iff
#print axioms Int.lt_of_not_ge
#print axioms Int.le_of_not_gt
#print axioms Int.not_le_of_gt
#print axioms Int.not_lt_of_ge
