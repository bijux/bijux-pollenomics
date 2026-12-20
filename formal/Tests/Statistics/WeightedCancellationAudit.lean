import Pollenomics.Statistics.WeightedCancellation

open Pollenomics

example : groupTotal (total rawDirection) [[⟨1, 2, 1⟩, ⟨3, 0, 2⟩]] = 9 := by decide
example : groupTotal spatialGroup [[⟨1, 2, 1⟩, ⟨3, 0, 2⟩]] = 1 := by decide
example : groupTotal excessNegative [[⟨1, 2, 1⟩, ⟨3, 0, 2⟩]] = 5 := by decide

#print axioms Pollenomics.normalized_and_signed
