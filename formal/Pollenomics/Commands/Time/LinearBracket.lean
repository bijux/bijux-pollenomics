import Pollenomics.Time.LinearBracket

open Lean
open Pollenomics

structure BracketRequest where
  lower : Int
  upper : Int
  point : Int
  meanLower : Int
  meanUpper : Int
  meanOut : Int
  sigmaLower : Int
  sigmaUpper : Int
  sigmaOut : Int
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String BracketRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok r =>
    if linearBracketCheck r.lower r.upper r.point r.meanLower r.meanUpper r.meanOut r.sigmaLower r.sigmaUpper r.sigmaOut then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
