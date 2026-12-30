import Pollenomics.Statistics.SharedLakeGap

open Pollenomics.SharedLakeGap

example : check [⟨1, 1, 2, 3, 4, 2, 3⟩, ⟨2, 5, 6, 2, 3, 5, 3⟩] 2 (-1) = true := by
  decide

example : check [⟨1, 1, 2, 3, 4, 2, 3⟩, ⟨1, 5, 6, 2, 3, 5, 3⟩] 2 (-1) = false := by
  decide

#print axioms Pollenomics.SharedLakeGap.check_minimum
