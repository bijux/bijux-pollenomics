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

/-- Reject fields that could be mistaken for a second metric weight. -/
def exactKeys (value : Json) (keys : List String) : Bool :=
  match value with
  | .obj fields => fields.size == keys.length && fields.all (fun key _ => keys.contains key)
  | _ => false

/-- The JSON decoder below must see exactly the one-weight request schema. -/
def strictSchema (value : Json) : Bool := Id.run do
  unless exactKeys value ["cells", "lambda", "scale", "bound", "pure"] do
    return false
  match value.getObjVal? "cells" with
  | .ok (.arr cells) => return cells.all (fun cell => exactKeys cell ["first", "second", "weight"])
  | _ => return false

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String Request := do
    let json ← Json.parse raw
    if strictSchema json && raw == json.compress then fromJson? json
    else throw "unexpected or noncanonical request"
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
