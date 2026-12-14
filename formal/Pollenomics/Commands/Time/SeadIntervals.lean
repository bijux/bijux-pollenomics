import Pollenomics.Time.SeadPhaseUniqueness

open Lean
open Pollenomics.SeadPhaseUniqueness

structure IntervalRequest where
  intervals : List (Nat × Nat)
  phases : List (Nat × Nat)
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String (List IntervalRequest) := do
    let json ← Json.parse raw
    fromJson? json
  match input with
  | .ok requests =>
    if requests.all (fun request => uniqueCheck request.intervals request.phases) then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
