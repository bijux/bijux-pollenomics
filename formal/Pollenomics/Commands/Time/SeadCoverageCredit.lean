import Pollenomics.Time.SeadCoverageCredit

open Lean
open Pollenomics.SeadCoverageCredit

structure CoverageRequest where
  roster : List (Nat × Nat × Nat)
  phases : List (Nat × Nat)
  denom : Nat
  reported : List Nat
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String (List CoverageRequest) := do
    let json ← Json.parse raw
    fromJson? json
  match input with
  | .ok requests =>
    if requests.all (fun site => sourceCreditCheck site.roster site.phases site.denom site.reported) then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
