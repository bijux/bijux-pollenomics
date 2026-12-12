import Pollenomics.Methods.LOVE.FiniteCovariance

open Lean
open Pollenomics.FiniteCovariance

structure FiniteCovarianceRequest where
  draws : List (List Int)
  width : Nat
  scale : Nat
  sample : Bool
  matrix : List (List Int)
  denominator : Int
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String FiniteCovarianceRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if finiteCovarianceCheck request.draws request.width request.scale request.sample
        request.matrix request.denominator then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
