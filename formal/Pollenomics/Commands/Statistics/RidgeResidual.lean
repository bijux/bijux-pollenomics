import Lean
import Pollenomics.Statistics.RidgeResidual

open Lean Pollenomics.RidgeResidual

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let decoded : Except String (List Claim) := do
    let json ← Json.parse raw
    fromJson? json
  match decoded with
  | .ok claims =>
    if !claims.isEmpty && claims.length ≤ 1000 && claims.all check then
      IO.println "ridge-residual-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
