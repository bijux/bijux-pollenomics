import Pollenomics.Methods.LOVE.Covariance

open Lean
open Pollenomics

structure CovarianceRequest where
  draws : List (List Int)
  weights : List Int
  matrix : List (List Int)
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String CovarianceRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    match request.draws with
    | [first, second, third] =>
      if covarianceCheck first second third request.weights request.matrix then
        IO.println "accepted"
        return 0
      else
        IO.println "rejected"
        return 1
    | _ =>
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
