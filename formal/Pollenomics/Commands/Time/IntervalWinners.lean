import Lean
import Pollenomics.Time.IntervalWinners

open Lean Pollenomics.IntervalWinners

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let decoded : Except String (List Claim) := do
    let json ← Json.parse raw
    fromJson? json
  match decoded with
  | .ok claims =>
    if !claims.isEmpty && claims.length ≤ 5000 && claims.all check then
      IO.println "interval-winners-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
