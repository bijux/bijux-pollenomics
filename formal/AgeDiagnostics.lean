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
  simp
  omega

#print axioms ageDecisionDiagnostic
#print axioms ageInsideDiagnostic
#print axioms ageOutsideDiagnostic
#print axioms Pollenomics.interval_overlap_iff
#print axioms Pollenomics.interval_contained_iff
