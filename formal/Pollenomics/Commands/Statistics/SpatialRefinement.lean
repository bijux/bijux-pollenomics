import Pollenomics.Statistics.SpatialRefinement
open Lean Pollenomics.SpatialRefinement

structure Request where
  parent : Ring
  children : List Ring
  lower : Nat
  upper : Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if checkCandidate request.parent request.children request.lower request.upper then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
