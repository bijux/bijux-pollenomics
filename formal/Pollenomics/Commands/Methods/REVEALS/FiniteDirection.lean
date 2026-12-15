import Pollenomics.Methods.REVEALS.DirectionDecision

open Lean
open Pollenomics.FiniteDirection

structure Row where
  taxon : String
  first : Int
  second : Int
  weight : Int
  deriving FromJson

structure Request where
  first_axis : List String
  second_axis : List String
  focal : String
  rows : List Row
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok r =>
    let names := r.rows.map (·.taxon)
    if names.isEmpty || names != r.first_axis || names != r.second_axis ||
        names.eraseDups.length != names.length || names.any (·.isEmpty) then
      IO.println "rejected"
      return 1
    else
      match r.rows.find? (fun p => p.taxon == r.focal) with
      | none =>
        IO.println "rejected"
        return 1
      | some focal =>
        let xs := r.rows.map fun p => (p.first, p.second, p.weight)
        match evaluateDirection focal.first focal.second xs with
        | .increasing =>
          IO.println "increasing"
          return 0
        | .decreasing =>
          IO.println "decreasing"
          return 0
        | .equal =>
          IO.println "equal"
          return 0
        | .unsupportedMixed =>
          IO.println "unsupported-mixed"
          return 2
        | .rejected =>
          IO.println "rejected"
          return 1
  | .error _ =>
    IO.println "rejected"
    return 1
