import Pollenomics.Time.SeadClaimWithdrawal

open Lean
open Pollenomics.SeadClaimWithdrawal

structure WithdrawalRow where
  tick : Nat
  budget : Nat
  robust : Bool
  deriving FromJson

structure SiteRequest where
  roster : List (Nat × Nat × Nat)
  rows : List WithdrawalRow
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String (List SiteRequest) := do
    let json ← Json.parse raw
    fromJson? json
  match input with
  | .ok requests =>
    if requests.all (fun site => site.rows.all (fun row =>
      resilienceCheck site.roster row.tick row.budget row.robust)) then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
