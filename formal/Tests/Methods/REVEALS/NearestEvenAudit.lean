import Pollenomics.Methods.REVEALS.NearestEven

open Pollenomics

example : nearestEvenPercentCheck 1 2000 0 = true := by decide
example : nearestEvenPercentCheck 1 2000 1 = false := by decide
example : nearestEvenPercentCheck 3 2000 1 = false := by decide
example : nearestEvenPercentCheck 3 2000 2 = true := by decide
example : nearestEvenPercentCheck 5001 10000000 1 = true := by decide
example : nearestEvenPercentCheck 4999 10000000 0 = true := by decide
example : nearestEvenPercentCheck 0 0 0 = false := by decide
example : nearestEvenPercentCheck 101 1 100000 = false := by decide
example : nearestEvenPercentCheck 0 1 1 = false := by decide

#print axioms Pollenomics.nearestEvenPercentCheck_sound
