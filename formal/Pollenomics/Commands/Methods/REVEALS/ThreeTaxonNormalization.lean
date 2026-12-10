import Pollenomics.Methods.REVEALS.ThreeTaxonNormalization

open Lean
open Pollenomics

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String ThreeTaxonRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if threeTaxonCheck request then
      IO.println "three-taxon-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
