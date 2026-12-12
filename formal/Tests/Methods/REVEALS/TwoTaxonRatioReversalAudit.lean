import Pollenomics.Methods.REVEALS.TwoTaxonResponseRatio

open Pollenomics.TwoTaxonResponseRatio

example : 13920 * 9 < 14625 * 11 := by decide
example : 14625 * 9 < 13920 * 11 := by decide

#print axioms Pollenomics.TwoTaxonResponseRatio.reversible_endpoints
