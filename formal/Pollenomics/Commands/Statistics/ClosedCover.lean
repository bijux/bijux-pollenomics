import Lean
import Pollenomics.Statistics.ClosedCover

open Lean Pollenomics.ClosedCover

structure Request where
  d : Int
  x : Int
  y : Int
  h : Int
  g : Int
  cover_num : Int
  cover_den : Int
  weight_num : Int
  weight_den : Int
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String Request := do
    let json ← Json.parse raw
    fromJson? json
  match input with
  | .ok request =>
    if check_candidate request.d request.x request.y request.h request.g
        request.cover_num request.cover_den request.weight_num request.weight_den then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
