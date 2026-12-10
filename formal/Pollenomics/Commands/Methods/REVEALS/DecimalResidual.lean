import Pollenomics.Methods.REVEALS.DecimalResidual

open Lean
open Pollenomics

structure DecimalResidualRequest where
  observed_num : Nat
  observed_den : Nat
  weight_num : Nat
  weight_total : Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String DecimalResidualRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if decimalResidualCheck request.observed_num request.observed_den request.weight_num request.weight_total then
      IO.println "decimal-residual-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
