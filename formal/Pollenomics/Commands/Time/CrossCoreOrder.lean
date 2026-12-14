import Pollenomics.Time.CrossCoreOrder

open Lean
open Pollenomics

structure CrossCoreOrderRequest where
  rows : List CrossOrderRow
  kept : List Int
  pairs : List (Int × Int)
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String CrossCoreOrderRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if request.rows.length ≤ 200 && request.kept.length ≤ 200 &&
        request.pairs.length ≤ 100 &&
        crossOrderCheck request.rows request.kept request.pairs then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
