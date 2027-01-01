import Lean
import Pollenomics.Time.FiniteMoment
open Lean Pollenomics.FiniteMoment

structure Entry where
  gap : Int
  stddev : Int
  numerator : Int
  denominator : Int
  flag : Bool
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String (List Entry) := do
    let value ← Json.parse raw
    fromJson? value
  match input with
  | .ok rows =>
    if !rows.isEmpty && rows.all (fun row => decide (0 ≤ row.gap ∧ 0 ≤ row.stddev) && screenCheck (row.gap * row.gap) (row.stddev * row.stddev) row.numerator row.denominator row.flag) then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
