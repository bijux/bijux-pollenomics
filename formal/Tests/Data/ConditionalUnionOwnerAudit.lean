import Pollenomics.Data.ConditionalUnionSharp

open Pollenomics.ConditionalUnionSharp

example (rows : List (Nat × Nat)) :
    max (firstTotal rows) (secondTotal rows) ≤ ownerLower rows :=
  owner_lower_preserves_information rows

example : ownerLower [(2, 0), (0, 2)] = 4 ∧
    max (firstTotal [(2, 0), (0, 2)]) (secondTotal [(2, 0), (0, 2)]) = 2 := by decide

#print axioms Pollenomics.ConditionalUnionSharp.owner_lower_preserves_information
