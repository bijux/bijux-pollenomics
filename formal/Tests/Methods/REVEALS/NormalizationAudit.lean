import Pollenomics.Methods.REVEALS.Normalization

open Pollenomics

example (a b total scale : Nat)
    (accepted : normalizationCheck a b total scale = true) :
    total = a + b ∧ 0 < total ∧ 0 < scale ∧
      a ≤ total ∧ b ≤ total ∧ b + a = total ∧
      (scale * a) * total = a * (scale * total) ∧
      (scale * b) * total = b * (scale * total) := by
  exact normalizationCheck_sound a b total scale accepted

example (a b total scale : Nat)
    (accepted : normalizationCheck a b total scale = true) :
    normalizationCheck b a total scale = true := by
  exact normalizationCheck_swapped a b total scale accepted

example : normalizationCheck 9 2 11 3 = true := by decide
example : normalizationCheck 0 2 2 3 = true := by decide
example : normalizationCheck 0 0 0 3 = false := by decide
example : normalizationCheck 9 2 11 0 = false := by decide
example : normalizationCheck 9 2 10 3 = false := by decide

#print axioms Pollenomics.normalizationCheck_sound
