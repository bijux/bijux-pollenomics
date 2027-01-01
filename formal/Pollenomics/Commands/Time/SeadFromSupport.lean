import Lean
import Pollenomics.Time.SeadFromSupport

open Lean
open Pollenomics.SeadFromSupport

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String (List Phase) := do
    let json ← Json.parse raw
    fromJson? json
  match input with
  | .ok phases =>
    if !phases.isEmpty && phases.all valid then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
