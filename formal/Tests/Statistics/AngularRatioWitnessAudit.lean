import Pollenomics.Statistics.AngularRatio
open Pollenomics.AngularRatio
example : selectedA threeSectorResponse < otherA threeSectorResponse ∧
    5*otherA threeSectorResponse < 4*(otherA threeSectorResponse+otherB threeSectorResponse) ∧
    5*otherA threeSectorResponse ≤ 4*(otherA threeSectorResponse+otherB threeSectorResponse) :=
  three_sector_ratio_witness
#print axioms Pollenomics.AngularRatio.three_sector_ratio_witness
