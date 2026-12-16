import Pollenomics.Time.InverseCalibration

open Pollenomics.InverseCalibration

example : check 0 10 5 200 240 220 20 40 30 1 4 = true := by decide
example : check 0 10 5 200 240 220 20 40 30 2 4 = false := by decide
example : check 0 10 0 200 240 200 20 40 20 1 4 = false := by decide
example : check 0 10 5 200 200 200 20 40 30 1 4 = false := by decide

#print axioms Pollenomics.InverseCalibration.checked_branch
