import Pollenomics.Data.SwedishVegetation
open Pollenomics.SwedishVegetation
example (x y a b e : Nat) (ha : a ≤ x + e) (hb : y ≤ b + e)
    (h : x + 2 * e < y) : a < b := by
  exact preserveOrder x y a b e ha hb h
#print axioms Pollenomics.SwedishVegetation.preserveOrder
