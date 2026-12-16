import Lean
import Pollenomics.Data.PointCoincidence

open Lean Pollenomics.PointCoincidence

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let parsed : Except String (List Claim) := do
    let json ← Json.parse raw
    fromJson? json
  match parsed with
  | .ok claims =>
    if !claims.isEmpty && claims.length ≤ 100 &&
        claims.all (fun claim => claim.records.length ≤ 5000 && check claim) then
      IO.println "coincident-points-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
