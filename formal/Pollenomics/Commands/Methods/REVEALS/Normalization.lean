import Pollenomics.Methods.REVEALS.Normalization

open Lean
open Pollenomics

structure NormalizationRequest where
  first : Nat
  second : Nat
  total : Nat
  scale : Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String NormalizationRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if normalizationCheck request.first request.second request.total request.scale then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
