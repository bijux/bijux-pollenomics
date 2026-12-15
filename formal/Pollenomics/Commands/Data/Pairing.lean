import Pollenomics.Data.Pairing

open Lean
open Pollenomics

structure PairingRequest where
  localKeys : List Key
  regionalKeys : List Key
  mapping : List Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String PairingRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if canonicalPairingCheck request.localKeys request.regionalKeys request.mapping then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
