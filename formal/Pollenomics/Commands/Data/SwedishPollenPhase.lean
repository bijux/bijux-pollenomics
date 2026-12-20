import Pollenomics.Data.SwedishPollenPhase

open Lean
open Pollenomics.SwedishPollenPhase

def exactFields (value : Json) (expected : List String) : Except String Unit := do
  let object ← value.getObj?
  if object.toList.map Prod.fst == expected then pure () else throw "unexpected fields"

def requestShape (value : Json) : Except String Unit := do
  exactFields value ["cells", "samples"]
  let samples ← (← value.getObjVal? "samples").getArr?
  let cells ← (← value.getObjVal? "cells").getArr?
  for sample in samples do
    exactFields sample ["age", "alnus", "native", "owner", "panel", "plantago", "site"]
  for cell in cells do
    exactFields cell ["bins", "hi", "lo", "statuses"]

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    requestShape json
    fromJson? json
  match decoded with
  | .ok request =>
    if check request then
      IO.println "swedish-phase-partition-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
