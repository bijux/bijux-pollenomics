import Pollenomics.Time.DepthGap

open Pollenomics

example (lower upper : Nat → Int) (gap : Int) (n : Nat) :
    DepthGapFeasible lower upper gap n ↔ DepthGapPairs lower upper gap n :=
  depthGap_feasible_iff_pairs lower upper gap n

example : depthGapCheck [⟨0, 4⟩, ⟨2, 5⟩] [0, 5] 5 0 1 = true := by decide
example : depthGapCheck [⟨0, 4⟩, ⟨2, 5⟩] [0, 4] 5 0 1 = false := by decide
example : depthGapCheck [⟨0, 4⟩, ⟨2, 5⟩] [0, 4] 4 0 1 = false := by decide

#print axioms Pollenomics.depthGap_feasible_iff_pairs
