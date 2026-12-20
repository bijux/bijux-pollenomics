import Pollenomics.Statistics.SwedishFigureBounds

open Lean Pollenomics.SwedishFigureBounds

structure Request where
  rows : List PrintedRow
  minimum : Nat
  weights : List Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    IO.println (Json.compress (toJson (sourceCheck request.rows, weightCheck request.minimum request.weights)))
    return 0
  | .error _ =>
    IO.println "rejected"
    return 1
