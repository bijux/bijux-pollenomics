import Pollenomics.Methods.REVEALS.PPEBox

open Lean
open Pollenomics

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String PPEBoxRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if ppeBoxCheck request then
      IO.println "ppe-box-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
