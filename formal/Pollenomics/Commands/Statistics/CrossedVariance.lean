import Pollenomics.Statistics.CrossedVariance

open Lean Pollenomics.CrossedVariance

def main : IO UInt32 := do
  let body ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse body
    fromJson? json
  match decoded with
  | .ok request =>
    if request.check then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
