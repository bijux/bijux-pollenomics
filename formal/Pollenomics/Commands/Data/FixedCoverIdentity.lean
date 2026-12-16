import Pollenomics.Data.FixedCoverIdentity
open Lean Pollenomics.FixedCoverIdentity

structure FixedCoverRequest where
  entries : List Entry
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String FixedCoverRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if check request.entries then
      IO.println "fixed-cover-identity-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
