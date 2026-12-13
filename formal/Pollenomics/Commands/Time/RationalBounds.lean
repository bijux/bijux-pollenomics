import Lean
import Pollenomics.Time.RationalBounds
open Lean Pollenomics.RationalBounds
structure Request where
  lowers : List Int
  uppers : List Int
  scale : Int
  maximum : Int
  minimum : Int
  compatible : Bool
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String Request := do
    let json ← Json.parse raw
    fromJson? json
  match input with
  | .ok r =>
    if r.lowers.length ≤ 10000 && r.uppers.length ≤ 10000 && check r.lowers r.uppers r.scale r.maximum r.minimum r.compatible then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
