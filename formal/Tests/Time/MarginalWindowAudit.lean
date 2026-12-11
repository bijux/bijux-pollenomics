import Pollenomics.Time.MarginalWindow

open Pollenomics

example (young old : Int) (d : Nat) (lower upper : Int) (overlap : Bool)
    (accepted : marginalWindowCheck young old d lower upper overlap = true) :
    0 < d ∧ young ≤ old ∧ lower < upper ∧
      (overlap = true ↔ young < upper * d ∧ lower * d ≤ old) := by
  exact marginalWindowCheck_sound young old d lower upper overlap accepted

example : marginalWindowCheck 2699 2700 1 2700 3200 true = true := by decide
example : marginalWindowCheck 3200 3201 1 2700 3200 false = true := by decide
example : marginalWindowCheck 3200 3201 1 2700 3200 true = false := by decide
example : marginalWindowCheck 2700 2699 1 2700 3200 true = false := by decide
example : marginalWindowCheck 2700 2700 0 2700 3200 true = false := by decide
example : marginalWindowCheck 5399 5400 2 2700 3200 true = true := by decide

#print axioms Pollenomics.marginalWindowCheck_sound
