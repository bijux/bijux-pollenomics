import Pollenomics.Data.ConditionalOwnerIncidence

open Lean
open Pollenomics.ConditionalOwnerIncidence

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if valid request then
      IO.println "owner-incidence-witness-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
