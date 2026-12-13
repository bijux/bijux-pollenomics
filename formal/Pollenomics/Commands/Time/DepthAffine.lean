import Pollenomics.Time.DepthAffine

open Lean
open Pollenomics

structure DepthAffineRequest where
  bands : List DepthAffineBand
  offsets : List Int
  scale : Nat
  slopeNum : Int
  slopeDen : Nat
  intercept : Int
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String DepthAffineRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if depthAffineCheck request.bands request.offsets request.scale request.slopeNum
        request.slopeDen request.intercept then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
