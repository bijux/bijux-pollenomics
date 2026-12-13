import Pollenomics.Time.DepthGap

open Lean
open Pollenomics

structure DepthGapRequest where
  bands : List DepthGapBand
  ages : List Int
  gap : Int
  i : Nat
  j : Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String DepthGapRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if depthGapCheck request.bands request.ages request.gap request.i request.j then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
