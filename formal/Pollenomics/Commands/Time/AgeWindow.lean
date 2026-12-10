import Pollenomics.Time.AgeWindow

open Lean
open Pollenomics

structure PointRequest where
  numerator : Int
  denominator : Nat
  lower : Int
  upper : Int
  selected : Bool
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String PointRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if pointCheck request.numerator request.denominator request.lower request.upper request.selected then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
