import Pollenomics.Data.SwedishVegetation
open Lean Pollenomics.SwedishVegetation
structure Request where
  cells : List Cell
  rows : List TargetRow
  deriving FromJson
def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if request.cells.length == 50 && request.rows.length == 150 && check request.cells request.rows then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
