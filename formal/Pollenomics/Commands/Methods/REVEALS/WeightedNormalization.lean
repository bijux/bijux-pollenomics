import Pollenomics.Methods.REVEALS.WeightedNormalization

open Lean
open Pollenomics

structure WeightedRequest where
  first : Nat
  second : Nat
  total : Nat
  left : WeightInput
  right : WeightInput
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String WeightedRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if weightedNormalizationCheck request.first request.second request.total request.left request.right then
      IO.println "weighted-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
