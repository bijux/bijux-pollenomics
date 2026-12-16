import Pollenomics.Statistics.BoundedPopulationVariance

open Lean
open Pollenomics.BoundedPopulationVariance

structure Request where
  mean : Int
  sd : Int
  scale : Int
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok r =>
    if decide (0 < r.scale ∧ 0 ≤ r.mean ∧ r.mean ≤ 100 * r.scale ∧ 0 ≤ r.sd) then
      if check r.mean r.sd r.scale then
        IO.println "bounded-population-compatible"
      else
        IO.println "bounded-population-violation"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
