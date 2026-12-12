import Pollenomics.Methods.REVEALS.TwoTaxonResponseRatio

open Pollenomics.TwoTaxonResponseRatio

example : (204 * 35) * 11 < (135 * 81) * 9 :=
  checked_down 204 81 135 35 10 1 9 11 (by decide) (by decide) (by decide)

#print axioms Pollenomics.TwoTaxonResponseRatio.checked_down
