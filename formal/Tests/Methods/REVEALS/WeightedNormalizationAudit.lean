import Pollenomics.Methods.REVEALS.WeightedNormalization

open Pollenomics

example (a b total : Nat) (left right : WeightInput)
    (accepted : weightedNormalizationCheck a b total left right = true) :
    WeightRelation a b left right ∧ total = a + b ∧ 0 < total := by
  exact weightedNormalizationCheck_sound a b total left right accepted

example : weightedNormalizationCheck 9 2 11 ⟨9, 2, 1, 1, 1⟩ ⟨1, 1, 1, 1, 1⟩ = true := by decide
example : weightedNormalizationCheck 9 2 11 ⟨9, 1, 1, 1, 1⟩ ⟨1, 1, 1, 1, 1⟩ = false := by decide
example : weightedNormalizationCheck 0 1 1 ⟨0, 1, 1, 1, 1⟩ ⟨1, 1, 1, 1, 1⟩ = true := by decide
example : weightedNormalizationCheck 0 0 0 ⟨0, 1, 1, 1, 1⟩ ⟨0, 1, 1, 1, 1⟩ = false := by decide
example : weightedNormalizationCheck 1 1 2 ⟨0, 1, 1, 1, 1⟩ ⟨0, 1, 1, 1, 1⟩ = false := by decide

#print axioms Pollenomics.weightedNormalizationCheck_sound
