import Pollenomics.Time.LinearBracket

open Pollenomics

example (l u x ml mu m sl su s : Int)
    (accepted : linearBracketCheck l u x ml mu m sl su s = true) :
    l < u ∧ l ≤ x ∧ x ≤ u ∧
    (u - l) * m = (u - x) * ml + (x - l) * mu ∧
    (u - l) * s = (u - x) * sl + (x - l) * su := by
  exact linearBracketCheck_sound l u x ml mu m sl su s accepted

example : linearBracketCheck 0 10 5 100 120 110 10 20 15 = true := by decide
example : linearBracketCheck 0 10 0 100 120 100 10 20 10 = true := by decide
example : linearBracketCheck 0 10 11 100 120 110 10 20 15 = false := by decide
example : linearBracketCheck 0 10 5 100 120 111 10 20 15 = false := by decide
example : linearBracketCheck 0 10 5 100 120 110 10 20 16 = false := by decide
#print axioms Pollenomics.linearBracketCheck_sound

example (l u x ml mu m sl su s : Int)
    (accepted : linearBracketCheck l u x ml mu m sl su s = true) :
    (min ml mu ≤ m ∧ m ≤ max ml mu) ∧ (min sl su ≤ s ∧ s ≤ max sl su) := by
  exact linearBracket_values_between l u x ml mu m sl su s
    (linearBracketCheck_sound l u x ml mu m sl su s accepted)

example : linearBracketCheck 0 10 5 120 100 110 20 10 15 = true := by decide
example : linearBracketCheck 0 10 10 100 120 120 10 20 20 = true := by decide
