import Pollenomics.Data.ConditionalUnionSharp

open Pollenomics Pollenomics.ConditionalUnionSharp

example (row : ConditionalUnionRow) (a b target : Nat)
    (first_cell : row.first = some a) (second_cell : row.second = some b)
    (accepted : rowMatches row = true)
    (lo : max a b ≤ target) (hi : target ≤ a + b) :
    row.lower = some (max a b) ∧ row.upper = some (a + b) ∧
    ∃ overlap : Nat, overlap = a + b - target ∧ overlap ≤ a ∧ overlap ≤ b ∧
      (firstMembers a).length = a ∧ (secondMembers a b overlap).length = b ∧
      (firstMembers a).Nodup ∧ (secondMembers a b overlap).Nodup ∧
      (∀ x, x ∈ firstMembers a ∨ x ∈ secondMembers a b overlap ↔ x < target) :=
  checked_row_attains row a b target first_cell second_cell accepted lo hi

#print axioms Pollenomics.ConditionalUnionSharp.checked_row_attains
