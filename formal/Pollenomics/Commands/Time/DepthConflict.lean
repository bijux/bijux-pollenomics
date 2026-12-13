import Pollenomics.Time.DepthAffine

open Lean
open Pollenomics

structure DepthConflictRequest where
  bands : List DepthConflictBand
  depthScale : Nat
  i : Nat
  j : Nat
  k : Nat
  l : Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String DepthConflictRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if depthConflictCheck request.bands request.depthScale request.i request.j request.k request.l then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
