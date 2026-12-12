import Pollenomics.Methods.LOVE.ForwardMass

open Lean
open Pollenomics

structure ForwardMassRequest where
  rings : List ForwardRing
  taxa : List ForwardTaxon
  masses : List Nat
  denominator : Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String ForwardMassRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if forwardMassCheck request.rings request.taxa request.masses request.denominator then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
