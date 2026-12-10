import Pollenomics.Methods.LOVE.Equation

open Lean
open Pollenomics

structure LoveEquationRequest where
  weight : Int
  total : Int
  regionSum : Int
  correction : Int
  regionDen : Int
  result : Int
  resultDen : Int
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String LoveEquationRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if loveEquationCheck request.weight request.total request.regionSum request.correction
        request.regionDen request.result request.resultDen then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
