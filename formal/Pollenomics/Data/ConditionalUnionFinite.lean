import Pollenomics.Data.ConditionalUnionSharp

namespace Pollenomics.ConditionalUnionFinite
open Pollenomics Pollenomics.ConditionalUnionSharp

structure Claim where
  row : Nat
  owner : Nat
  capacity : Nat
  target : Nat
  deriving Lean.FromJson

def check (rows : List ConditionalUnionRow) (claim : Claim) : Bool :=
  match rows[claim.row]? with
  | none => false
  | some row => match row.first, row.second with
    | some a, some b => rowMatches row &&
        decide (row.owner = claim.owner ∧ max a b ≤ claim.target ∧
          claim.target ≤ a + b ∧ claim.target ≤ claim.capacity)
    | _, _ => false

theorem checked_attainment (rows : List ConditionalUnionRow) (claim : Claim)
    (row : ConditionalUnionRow) (a b : Nat)
    (selected : rows[claim.row]? = some row)
    (first : row.first = some a) (second : row.second = some b)
    (accepted : check rows claim = true) :
    row.owner = claim.owner ∧
    ∃ overlap : Nat,
      (firstMembers a).length = a ∧ (secondMembers a b overlap).length = b ∧
      (firstMembers a).Nodup ∧ (secondMembers a b overlap).Nodup ∧
      (∀ x, x ∈ firstMembers a ∨ x ∈ secondMembers a b overlap ↔ x < claim.target) ∧
      (∀ x, x ∈ firstMembers a ∨ x ∈ secondMembers a b overlap → x < claim.capacity) := by
  simp only [check, selected, first, second, Bool.and_eq_true, decide_eq_true_eq] at accepted
  obtain ⟨owner, lo, hi, within⟩ := accepted.2
  obtain ⟨overlap, _, _, _, lenA, lenB, ndA, ndB, membership⟩ :=
    every_union_count a b claim.target lo hi
  refine ⟨owner, overlap, lenA, lenB, ndA, ndB, membership, ?_⟩
  intro x present
  have lt := (membership x).mp present
  omega

end Pollenomics.ConditionalUnionFinite
