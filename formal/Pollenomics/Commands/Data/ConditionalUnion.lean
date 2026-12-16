import Pollenomics.Data.ConditionalUnionFinite

open Lean
open Pollenomics

structure ConditionalUnionRequest where
  rows : List ConditionalUnionRow
  disjoint : Bool
  lower : Option Nat
  upper : Option Nat
  deriving FromJson

def conditionalUnionFiniteCheck (r : ConditionalUnionRequest) (claim : Pollenomics.ConditionalUnionFinite.Claim) : Bool :=
  conditionalUnionCheck r.rows r.disjoint r.lower r.upper &&
    Pollenomics.ConditionalUnionFinite.check r.rows claim

theorem conditionalUnionFiniteCheck_sound (r : ConditionalUnionRequest) (claim : Pollenomics.ConditionalUnionFinite.Claim)
    (row : ConditionalUnionRow) (a b : Nat) (selected : r.rows[claim.row]? = some row)
    (first : row.first = some a) (second : row.second = some b)
    (accepted : conditionalUnionFiniteCheck r claim = true) :
    row.owner = claim.owner ∧ ∃ overlap : Nat,
      (Pollenomics.ConditionalUnionSharp.firstMembers a).length = a ∧
      (Pollenomics.ConditionalUnionSharp.secondMembers a b overlap).length = b ∧
      (Pollenomics.ConditionalUnionSharp.firstMembers a).Nodup ∧
      (Pollenomics.ConditionalUnionSharp.secondMembers a b overlap).Nodup ∧
      (∀ x, x ∈ Pollenomics.ConditionalUnionSharp.firstMembers a ∨
        x ∈ Pollenomics.ConditionalUnionSharp.secondMembers a b overlap ↔ x < claim.target) ∧
      (∀ x, x ∈ Pollenomics.ConditionalUnionSharp.firstMembers a ∨
        x ∈ Pollenomics.ConditionalUnionSharp.secondMembers a b overlap → x < claim.capacity) := by
  simp only [conditionalUnionFiniteCheck, Bool.and_eq_true] at accepted
  exact Pollenomics.ConditionalUnionFinite.checked_attainment r.rows claim row a b
    selected first second accepted.2

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String (ConditionalUnionRequest × Option Pollenomics.ConditionalUnionFinite.Claim) := do
    let json ← Json.parse input
    let request ← fromJson? json
    let claim ← match json.getObjVal? "finite_owner" with
      | .error _ => pure none
      | .ok _ => some <$> json.getObjValAs? Pollenomics.ConditionalUnionFinite.Claim "finite_owner"
    pure (request, claim)
  match decoded with
  | .ok (request, claim) =>
    let accepted := match claim with
      | none => conditionalUnionCheck request.rows request.disjoint request.lower request.upper
      | some c => conditionalUnionFiniteCheck request c
    if accepted then
      IO.println (if claim.isSome then "finite-owner-accepted" else "accepted")
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
