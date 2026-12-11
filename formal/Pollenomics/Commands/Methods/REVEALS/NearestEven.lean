import Pollenomics.Methods.REVEALS.NearestEven

open Lean
open Pollenomics

structure NearestEvenRequest where
  numerator : Nat
  denominator : Nat
  thousandths : Nat
  units : String
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String NearestEvenRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok r =>
    if r.units == "percent" && nearestEvenPercentCheck r.numerator r.denominator r.thousandths then
      IO.println "nearest-even-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
