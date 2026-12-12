import Pollenomics.Methods.REVEALS.TwoTaxonResponseRatio

open Pollenomics.TwoTaxonResponseRatio

example : (160*87) * (9*10) < (225*65) * (11*10) ∧
    (225*65) * (9*10) < (160*87) * (11*10) :=
  checked_crossing 160 65 225 87 10 1 (by decide)

#print axioms Pollenomics.TwoTaxonResponseRatio.checked_crossing
