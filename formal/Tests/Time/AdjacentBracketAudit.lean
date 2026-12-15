import Pollenomics.Time.AdjacentBracket

open Pollenomics.AdjacentBracket

example : check [0, 5, 15] 0 0 5 2 = true := by decide
example : check [0, 5, 15] 0 0 15 2 = false := by decide
example : check [0, 5, 15] 0 0 5 5 = false := by decide
example : check [0, 5, 15] 1 5 15 5 = true := by decide
example : check [0, 5, 15] 1 5 15 15 = true := by decide
example : check [0, 5, 15] 1 5 15 16 = false := by decide

#print axioms Pollenomics.AdjacentBracket.check_sound
