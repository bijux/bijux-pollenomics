import Pollenomics.Statistics.DirectionalCancellation

open Lean Pollenomics

structure DirectionalRequest where
  positive : Nat
  negative : Nat
  signed : Int
  absolute : Nat
  cancellation : Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String (Array DirectionalRequest) := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok rows =>
    let decisions := rows.map fun row => directionalCancellationCheck row.positive row.negative row.signed row.absolute row.cancellation
    IO.println (Json.compress (toJson decisions))
    return 0
  | .error _ =>
    IO.println "rejected"
    return 1
