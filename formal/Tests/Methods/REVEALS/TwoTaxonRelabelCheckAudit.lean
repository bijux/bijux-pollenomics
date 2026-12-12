import Pollenomics.Methods.REVEALS.TwoTaxonRelabel

open Pollenomics.TwoTaxonRelabel

example : minimumCheck 160 65 225 87 3 1 (-2) = true := by decide
example : minimumCheck 160 65 225 87 2 1 (-1) = false := by decide
example : minimumCheck 0 0 225 87 0 0 0 = false := by decide
example : minimumCheck 160 65 225 87 3 66 0 = false := by decide

#print axioms Pollenomics.TwoTaxonRelabel.minimumCheck_sound
