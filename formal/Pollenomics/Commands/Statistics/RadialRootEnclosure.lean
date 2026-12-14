import Lean
import Pollenomics.Statistics.RadialRootEnclosure

open Lean Pollenomics.RadialRootEnclosure

structure Request where
  u : Int
  k : Int
  scale : Int
  lower : Int
  upper : Int
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String Request := do
    let json ← Json.parse raw
    fromJson? json
  match input with
  | .ok request =>
    if check request.u request.k request.scale request.lower request.upper then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
