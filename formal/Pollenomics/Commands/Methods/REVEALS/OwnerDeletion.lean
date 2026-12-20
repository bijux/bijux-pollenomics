import Pollenomics.Methods.REVEALS.OwnerDeletion

open Lean
open Pollenomics.OwnerDeletion

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if check request then
      IO.println "owner-deletion-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
