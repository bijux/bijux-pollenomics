import Pollenomics.Time.DepthGap

open Pollenomics

example (bands : List DepthGapBand) (ages : List Int) (gap : Int) (i j : Nat)
    (accepted : depthGapCheck bands ages gap i j = true) :
    DepthGapFeasible (depthGapLower bands) (depthGapUpper bands) gap bands.length ∧
    ¬ DepthGapFeasible (depthGapLower bands) (depthGapUpper bands) (gap+1) bands.length :=
  depthGapCheck_sound bands ages gap i j accepted

#print axioms Pollenomics.depthGapCheck_sound
