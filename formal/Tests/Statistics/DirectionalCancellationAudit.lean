import Pollenomics.Statistics.DirectionalCancellation

open Pollenomics

example : directionalCancellationCheck 4 3 1 1 3 = true := by decide
example : directionalCancellationCheck 4 3 1 0 3 = false := by decide
example : directionalCancellationCheck 0 0 0 0 0 = true := by decide

#print axioms Pollenomics.directionalCancellationCheck_sound
