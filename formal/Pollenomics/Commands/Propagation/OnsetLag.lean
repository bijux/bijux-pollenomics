import Pollenomics.Propagation.OnsetLag

open Lean
open Pollenomics.OnsetLag

structure Request where
  cases : List Case
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if batchCheck request.cases then
      IO.println "onset-lag-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
