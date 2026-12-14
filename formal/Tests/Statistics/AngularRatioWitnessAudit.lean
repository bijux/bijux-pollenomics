import Pollenomics.Statistics.AngularRatio
open Pollenomics.AngularRatio
example : (0 : Int) < 5 ∧ 0 < selectedA threeSectorResponse+selectedB threeSectorResponse ∧
    0 < otherA threeSectorResponse+otherB threeSectorResponse ∧
    5*otherA threeSectorResponse ≤ 4*(otherA threeSectorResponse+otherB threeSectorResponse) :=
  three_sector_ratio_witness
#print axioms Pollenomics.AngularRatio.three_sector_ratio_witness
