import Pollenomics.Time.SeadGapCardinality

open Lean
open Pollenomics.SeadGapCardinality

structure GapRequest where
  phases : List (Nat × Nat)
  reportedGaps : List (Nat × Nat)
  covered : Nat
  gapYears : Nat
  hull : Nat
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String (List GapRequest) := do
    let json ← Json.parse raw
    fromJson? json
  match input with
  | .ok requests =>
    if requests.all (fun request =>
      countsCheck request.phases request.reportedGaps request.covered request.gapYears request.hull) then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
