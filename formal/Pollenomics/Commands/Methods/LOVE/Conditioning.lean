import Pollenomics.Methods.LOVE.Conditioning

open Lean
open Pollenomics

structure ConditioningRequest where
  raw : List Int
  clipped : List Int
  total : Int
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String ConditioningRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if conditionedCheck request.raw request.clipped request.total then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
