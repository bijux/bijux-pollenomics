import Pollenomics.Statistics.StandardErrorTriangle

open Lean
open Pollenomics

structure TriangleRequest where
  a : Int
  b : Int
  c : Int
  epsilon : Int
  notExcluded : Bool
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String (Array TriangleRequest) := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok requests =>
    let decisions := requests.map fun r => triangleEnvelopeCheck r.a r.b r.c r.epsilon r.notExcluded
    IO.println (Json.compress (toJson decisions))
    return 0
  | .error _ =>
    IO.println "rejected"
    return 1
