import Lean
import Pollenomics.Statistics.JointCover

open Lean Pollenomics.JointCover
structure Request where
  cells : List Weighted
  lambda : Nat
  scale : Nat
  bound : Nat
  pure : Nat
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String Request := do
    let json ← Json.parse raw
    fromJson? json
  match input with
  | .ok request =>
    if request.cells.length ≤ 1000 && check request.cells request.lambda request.scale request.bound && checkPure request.cells request.pure then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
