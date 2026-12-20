import Pollenomics.Data.CerealScreen

open Lean
open Pollenomics.CerealScreen

def exactFields (value : Json) (expected : List String) : Except String Unit := do
  let object ← value.getObj?
  if object.toList.map Prod.fst == expected then pure () else throw "unexpected fields"

def requestShape (value : Json) : Except String Unit := do
  exactFields value ["always", "grids", "groupingDifferences", "never", "oldestHits", "uncertain"]
  let grids ← (← value.getObjVal? "grids").getArr?
  for grid in grids do
    exactFields grid ["oldest", "owner", "rows"]
    let rows ← (← grid.getObjVal? "rows").getArr?
    for row in rows do
      exactFields row ["groupSe", "mean", "meanA", "meanB", "seA", "seB", "window"]

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    requestShape json
    fromJson? json
  match decoded with
  | .ok request =>
    if check request then
      IO.println "cereal-oldest-screen-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
