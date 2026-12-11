import Pollenomics.Data.ConditionalUnion

open Pollenomics

example : 5 ≤ 7 ∧ 4 ≤ 7 ∧ 7 ≤ 5+4 := by
  exact conditionalUnion_bounds 5 4 2 7 (by decide) (by decide) (by decide)
example : ∃ missing union : Nat, 4 ≤ union ∧ 100 < union ∧ union = 4 + missing := by
  exact omittedCategory_unbounded 4 100

#print axioms Pollenomics.conditionalUnion_bounds
