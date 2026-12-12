import Pollenomics.Methods.REVEALS.TwoTaxonResponseRatio

open Pollenomics.TwoTaxonResponseRatio

example : (408 * 36) * 11 < (506 * 68) * 9 :=
  checked_up 506 36 408 68 10 1 11 9 (by decide) (by decide) (by decide)

#print axioms Pollenomics.TwoTaxonResponseRatio.checked_up
