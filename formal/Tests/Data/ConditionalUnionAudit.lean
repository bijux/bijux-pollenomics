import Pollenomics.Data.ConditionalUnion

-- For category counts 2 and 6, every possible overlap gives a union in 6–8.
example : 2 ≤ 8 ∧ 6 ≤ 8 ∧ 8 ≤ 2 + 6 :=
  Pollenomics.conditionalUnion_bounds 2 6 0 8 (by decide) (by decide) (by decide)
example : 2 ≤ 7 ∧ 6 ≤ 7 ∧ 7 ≤ 2 + 6 :=
  Pollenomics.conditionalUnion_bounds 2 6 1 7 (by decide) (by decide) (by decide)
example : 2 ≤ 6 ∧ 6 ≤ 6 ∧ 6 ≤ 2 + 6 :=
  Pollenomics.conditionalUnion_bounds 2 6 2 6 (by decide) (by decide) (by decide)

open Pollenomics

example : 5 ≤ 7 ∧ 4 ≤ 7 ∧ 7 ≤ 5+4 := by
  exact conditionalUnion_bounds 5 4 2 7 (by decide) (by decide) (by decide)
example : ∃ missing union : Nat, 4 ≤ union ∧ 100 < union ∧ union = 4 + missing := by
  exact omittedCategory_unbounded 4 100

#print axioms Pollenomics.conditionalUnion_bounds
