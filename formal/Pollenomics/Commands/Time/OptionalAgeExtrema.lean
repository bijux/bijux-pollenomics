import Lean
import Pollenomics.Time.OptionalAgeExtrema

open Lean Pollenomics.OptionalAgeExtrema
structure Request where
  young : List (Option Int)
  old : List (Option Int)
  resultYoung : Option Int
  resultOld : Option Int
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String (List Request) := do
    let json ← Json.parse raw
    fromJson? json
  match input with
  | .ok rows =>
    if rows.length ≤ 5000 && rows.all (fun r => check r.young r.old r.resultYoung r.resultOld) then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
