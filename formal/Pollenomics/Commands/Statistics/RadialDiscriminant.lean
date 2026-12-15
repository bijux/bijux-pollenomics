import Lean
import Pollenomics.Statistics.RadialDiscriminant

open Lean Pollenomics.RadialDiscriminant

structure Request where
  ax : Int
  ay : Int
  bx : Int
  by_ : Int
  x : Int
  y : Int
  scale : Int
  p : Int
  q : Int
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String Request := do
    let json ← Json.parse raw
    fromJson? json
  match input with
  | .ok request =>
    if checkFieldCandidate request.ax request.ay request.bx request.by_ request.x request.y request.scale request.p request.q then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
