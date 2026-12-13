import Pollenomics.Time.DepthGap

open Pollenomics

example (bands : List DepthGapBand) (ages : List Int) (gap : Int) (i j : Nat)
    (accepted : depthGapCheck bands ages gap i j = true) (other : Int)
    (larger : gap < other) :
    ¬ DepthGapFeasible (depthGapLower bands) (depthGapUpper bands) other bands.length :=
  depthGapCheck_maximal bands ages gap i j accepted other larger

#print axioms Pollenomics.depthGapCheck_maximal
