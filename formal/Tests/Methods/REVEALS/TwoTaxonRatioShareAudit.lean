import Pollenomics.Methods.REVEALS.TwoTaxonResponseRatio

open Pollenomics.TwoTaxonResponseRatio

example : ((160 * 10) * (225 * 10 + 87 * 9) <
    (225 * 10) * (160 * 10 + 65 * 11)) ↔
    ((160 * 87) * 9 < (225 * 65) * 11) :=
  share_direction 160 65 225 87 11 9 10 (by decide)

#print axioms Pollenomics.TwoTaxonResponseRatio.share_direction
