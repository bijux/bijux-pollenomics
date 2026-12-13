import Pollenomics.Data.HydeScenarioSupport

open Lean Pollenomics.HydeScenarioSupport

structure Request where
  points : List Point
  count : Nat
  lowerZeros : Nat
  baseZeros : Nat
  upperZeros : Nat
  violations : Nat
  lowerBound : Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if request.points.length ≤ 12000 &&
        check request.points request.count request.lowerZeros request.baseZeros
          request.upperZeros request.violations request.lowerBound then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
