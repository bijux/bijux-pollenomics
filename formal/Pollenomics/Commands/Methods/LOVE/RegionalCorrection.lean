import Pollenomics.Methods.LOVE.RegionalCorrection

open Lean
open Pollenomics

structure RegionalCorrectionRequest where
  terms : List Nat
  numerator : Nat
  denominator : Nat
  result : Nat
  resultDen : Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String RegionalCorrectionRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if regionalCorrectionCheck request.terms request.numerator request.denominator request.result request.resultDen then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
