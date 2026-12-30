import Pollenomics.Statistics.SharedLakeGap

open Lean Pollenomics.SharedLakeGap

structure Request where
  rows : List Row
  greatestLower : Int
  leastUpper : Int
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if check request.rows request.greatestLower request.leastUpper then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
