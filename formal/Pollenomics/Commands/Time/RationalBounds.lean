import Lean
import Pollenomics.Time.DepthSourceRoster
open Lean Pollenomics.DepthSourceRoster
structure Request where
  rows : List RawRow
  depthScale : Int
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
    if r.rows.length ≤ 141 && rawCheck r.rows r.depthScale r.scale r.maximum r.minimum r.compatible then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
