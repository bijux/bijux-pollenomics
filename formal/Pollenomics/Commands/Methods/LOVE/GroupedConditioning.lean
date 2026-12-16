import Pollenomics.Methods.LOVE.GroupedConditioning

open Lean Pollenomics.LoveGroupedConditioning

structure Request where
  groups : List (List Int)
  post : List Int
  pre : List Int
  postTotal : Int
  preTotal : Int
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if check request.groups request.post request.pre request.postTotal request.preTotal then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
