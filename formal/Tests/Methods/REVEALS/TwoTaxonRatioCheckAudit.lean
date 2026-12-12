import Pollenomics.Methods.REVEALS.TwoTaxonResponseRatio

open Pollenomics.TwoTaxonResponseRatio

example : check 506 36 408 68 1 1 1 = true := by decide
example : check 204 81 135 35 1 1 2 = true := by decide
example : check 160 65 225 87 1 1 3 = true := by decide
example : check 160 65 225 87 1 1 1 = false := by decide
example : check 160 65 225 87 0 1 3 = false := by decide
example : check 160 65 225 87 1 0 3 = false := by decide
example : classify 11 9 = 0 := by decide

#print axioms Pollenomics.TwoTaxonResponseRatio.check_sound
