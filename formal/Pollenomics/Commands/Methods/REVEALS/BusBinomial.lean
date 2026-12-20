import Pollenomics.Methods.REVEALS.BusBinomial

open Lean
open Pollenomics.BusBinomial

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let parsed : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match parsed with
  | .ok request =>
    if check request then
      IO.println "bus-binomial-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
