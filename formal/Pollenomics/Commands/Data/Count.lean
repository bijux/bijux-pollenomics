import Pollenomics.Data.Count

open Lean
open Pollenomics

structure CountRequest where
  source : List Nat
  observed : List Nat
  total : Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String CountRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if countCheck request.source request.observed request.total then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
