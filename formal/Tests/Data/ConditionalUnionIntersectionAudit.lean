import Pollenomics.Data.ConditionalUnionSharp

open Pollenomics.ConditionalUnionSharp

example (a b overlap x : Nat) (ha : overlap ≤ a) (hb : overlap ≤ b) :
    (x ∈ firstMembers a ∧ x ∈ secondMembers a b overlap) ↔ x ∈ secondMembers a overlap overlap :=
  intersection_witness a b overlap x ha hb

#print axioms Pollenomics.ConditionalUnionSharp.intersection_witness
