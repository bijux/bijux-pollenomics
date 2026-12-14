import Pollenomics.Time.SeadClaimCover

open Lean
open Pollenomics.SeadClaimCover

structure CoverRequest where
  roster : List (Nat × Nat)
  selected : List (Nat × Nat)
  phases : List (Nat × Nat)
  witnesses : List Nat
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String (List CoverRequest) := do
    let json ← Json.parse raw
    fromJson? json
  match input with
  | .ok requests =>
    if requests.all (fun r => coverCheck r.roster r.selected r.phases r.witnesses) then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
