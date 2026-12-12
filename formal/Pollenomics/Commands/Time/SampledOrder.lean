import Pollenomics.Time.SampledOrder

open Lean
open Pollenomics

structure SampledOrderRequest where
  depthA : Int
  depthB : Int
  ageA : Int
  ageB : Int
  denominator : Nat
  relation : Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String SampledOrderRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok r =>
    if sampledOrderCheck r.depthA r.depthB r.ageA r.ageB r.denominator r.relation then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
