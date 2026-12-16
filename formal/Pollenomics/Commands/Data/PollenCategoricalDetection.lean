import Pollenomics.Data.PollenCategoricalDetection
open Lean Pollenomics.PollenCategoricalDetection

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Claim := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok claim =>
    if !resourceSupported claim then
      IO.println "unsupported"
      return 2
    if check claim then
      IO.println "categorical-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
