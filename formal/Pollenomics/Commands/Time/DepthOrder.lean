import Pollenomics.Time.DepthOrder

open Lean
open Pollenomics

structure ChronOrderRequest where
  bands : List ChronBand
  indices : List Nat
  ticks : List Int
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String ChronOrderRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if chronOrderCheck request.bands request.indices request.ticks then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
