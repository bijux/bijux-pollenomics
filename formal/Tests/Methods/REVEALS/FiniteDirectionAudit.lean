import Pollenomics.Methods.REVEALS.FiniteDirection

open Pollenomics.FiniteDirection

example : increasingCheck 1 2 [(1, 2, 1), (2, 1, 1), (0, 0, 1)] = true := by decide
example : decreasingCheck 2 1 [(2, 1, 1), (1, 2, 1)] = true := by decide
example : equalCheck 1 2 [(1, 2, 1), (2, 4, 1)] = true := by decide
example : equalCheck 0 0 [] = false := by decide
example : increasingCheck 1 2 [(1, 2, 1), (2, 1, 0)] = false := by decide
example : increasingCheck 1 2 [(1, 2, 1), (2, 1, 1), (1, 4, 1)] = false := by decide

#print axioms Pollenomics.FiniteDirection.increasingCheck_sound
