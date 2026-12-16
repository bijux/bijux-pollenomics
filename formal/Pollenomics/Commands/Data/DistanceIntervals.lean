import Lean
import Pollenomics.Data.DistanceIntervals

open Lean Pollenomics.DistanceIntervals

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let parsed : Except String (List Claim) := do
    let json ← Json.parse raw
    fromJson? json
  match parsed with
  | .ok claims =>
    if !claims.isEmpty && claims.length ≤ 500 &&
        claims.all (fun claim => claim.intervals.length ≤ 5000 && check claim) then
      IO.println "distance-intervals-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
