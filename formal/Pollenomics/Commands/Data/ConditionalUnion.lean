import Pollenomics.Data.ConditionalUnion

open Lean
open Pollenomics

structure ConditionalUnionRequest where
  rows : List ConditionalUnionRow
  disjoint : Bool
  lower : Option Nat
  upper : Option Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String ConditionalUnionRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if conditionalUnionCheck request.rows request.disjoint request.lower request.upper then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
