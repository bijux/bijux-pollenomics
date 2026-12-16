import Lean
import Pollenomics.Statistics.AnchorShare

open Lean Pollenomics.AnchorShare

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let parsed : Except String (List Claim) := do
    let json ← Json.parse raw
    fromJson? json
  match parsed with
  | .ok claims =>
    if !claims.isEmpty && claims.length ≤ 5000 && claims.all check then
      IO.println "anchor-share-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
