import Pollenomics.Time.AdjacentBracket

open Lean
open Pollenomics.AdjacentBracket

structure AdjacentRequest where
  axis : List Int
  index : Nat
  lower : Int
  upper : Int
  point : Int
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String (List AdjacentRequest) := do
    let json ← Json.parse raw
    fromJson? json
  match input with
  | .ok requests =>
    if !requests.isEmpty && requests.all (fun r => check r.axis r.index r.lower r.upper r.point) then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
