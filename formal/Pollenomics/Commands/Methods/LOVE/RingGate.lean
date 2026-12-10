import Pollenomics.Methods.LOVE.RingGate

open Lean
open Pollenomics

structure LoveRingGateRequest where
  inner_num : Nat
  inner_den : Nat
  threshold_num : Nat
  threshold_den : Nat
  observed : Bool
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String LoveRingGateRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if loveRingGateCheck request.inner_num request.inner_den request.threshold_num request.threshold_den request.observed then
      IO.println "ring-gate-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
