import Pollenomics.Methods.LOVE.FiniteDiagonal

open Lean
open Pollenomics

structure FiniteDiagonalRequest where
  values : List Int
  scale : Nat
  numerator : Int
  denominator : Int
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String (Array FiniteDiagonalRequest) := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok requests =>
    let results := requests.map fun r => finiteDiagonalCheck r.values r.scale r.numerator r.denominator
    IO.println (Json.compress (toJson results))
    return 0
  | .error _ =>
    IO.println "rejected"
    return 1
