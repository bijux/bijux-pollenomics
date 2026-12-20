import Lean
import Pollenomics.Statistics.ConditionalMoment
open Lean Pollenomics.ConditionalMoment

structure Entry where
  mean : Int
  variance : Int
  floor : Int
  baseline : Int
  tailFlag : Bool
  floorFlag : Bool
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String (List Entry) := do
    let value ← Json.parse raw
    fromJson? value
  match input with
  | .ok rows =>
    if !rows.isEmpty && rows.all (fun row => screenCheck row.mean row.variance row.floor row.baseline row.tailFlag row.floorFlag) then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
