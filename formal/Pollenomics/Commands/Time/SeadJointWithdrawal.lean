import Pollenomics.Time.SeadJointWithdrawalRows

open Lean
open Pollenomics.JointWithdrawal

structure WithdrawalRequest where
  roster : List (Nat × Nat × Nat)
  phases : List (Nat × Nat)
  budget : Nat
  claimed : Nat
  pointwise : Nat
  witness : List Nat
  lost : List Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String (List WithdrawalRequest) := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok requests =>
    if !requests.isEmpty && requests.all (fun r => indexedJointCheck r.roster r.phases r.budget r.claimed r.pointwise r.witness r.lost) then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
