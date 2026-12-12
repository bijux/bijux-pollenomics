import Pollenomics.Time.SampledOrder

open Pollenomics

example (da db aa ab : Int) (den relation : Nat)
    (accepted : sampledOrderCheck da db aa ab den relation = true) :
    0 < den ∧ da < db ∧
      relation = (if aa < ab then 0 else if aa = ab then 1 else 2) := by
  exact sampledOrderCheck_sound da db aa ab den relation accepted

example : sampledOrderCheck 0 1 (-2) 0 1 0 = true := by decide
example : sampledOrderCheck 0 1 2 2 1 1 = true := by decide
example : sampledOrderCheck 0 1 2 1 1 2 = true := by decide
example : sampledOrderCheck 0 0 2 1 1 2 = false := by decide
example : sampledOrderCheck 0 1 2 1 1 0 = false := by decide
example : sampledOrderCheck 0 1 1 2 0 0 = false := by decide

#print axioms Pollenomics.sampledOrderCheck_sound
