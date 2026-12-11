import Pollenomics.Data.ConditionalUnion

open Pollenomics

example : cellLower none (some 4) = some 4 := by decide
example : cellUpper none (some 4) = none := by decide
example : cellUpper (some 0) (some 4) = some 4 := by decide
example : cellLower none none = none := by decide

#print axioms Pollenomics.conditionalUnionCheck_sound
