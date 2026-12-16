import Pollenomics.Data.HydeSharedFrontier
open Lean Pollenomics.HydeSharedFrontier

structure HydeSharedFrontierRequest where
  tables : List (List (List Nat))
  budget : Nat
  claimed : List (List Nat)
  witnesses : List (List Nat)
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String HydeSharedFrontierRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok r =>
    if check r.tables r.budget r.claimed r.witnesses then
      IO.println "shared-frontier-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
