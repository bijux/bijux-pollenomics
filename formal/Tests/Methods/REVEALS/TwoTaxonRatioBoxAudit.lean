import Pollenomics.Methods.REVEALS.TwoTaxonResponseRatio

open Pollenomics.TwoTaxonResponseRatio

example : 14688 * 11 < 34408 * 9 := by decide
example : classify 34408 14688 = 1 := by decide
example : classify 13920 14625 = 3 := by decide

#print axioms Pollenomics.TwoTaxonResponseRatio.robust_direction
