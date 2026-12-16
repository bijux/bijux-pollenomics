import Pollenomics.Methods.LOVE.FiniteCovarianceWeights

open Lean
open Pollenomics.FiniteCovariance
open Pollenomics.FiniteCovarianceWeights

structure FiniteCovarianceRequest where
  draws : List (List Int)
  width : Nat
  scale : Nat
  sample : Bool
  matrix : List (List Int)
  denominator : Int
  deriving FromJson

structure WeightInput where
  numerator : Int
  denominator : Nat
  deriving FromJson

structure WeightedRequest where
  weights : List WeightInput
  numerator : Int
  denominator : Int
  deriving FromJson

def weightedInput (json : Json) : Except String (Option WeightedRequest) := do
  match json.getObjVal? "weighted" with
  | .error _ => return none
  | .ok _ => return some (← json.getObjValAs? WeightedRequest "weighted")

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String (FiniteCovarianceRequest × Option WeightedRequest) := do
    let json ← Json.parse input
    let request ← fromJson? json
    return (request, ← weightedInput json)
  match decoded with
  | .ok (request, weighted) =>
    let accepted : Bool := match weighted with
      | none => finiteCovarianceCheck request.draws request.width request.scale request.sample
          request.matrix request.denominator
      | some w => weightedCovarianceCheck request.draws request.width request.scale request.sample
          request.matrix request.denominator (w.weights.map (fun p => (p.numerator, p.denominator)))
          w.numerator w.denominator
    if accepted then
      IO.println (if weighted.isSome then "weighted-accepted" else "accepted")
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
