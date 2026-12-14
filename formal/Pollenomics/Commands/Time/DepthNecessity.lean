import Pollenomics.Time.DepthNecessity

open Lean
open Pollenomics

structure BandNecessityRequest where
  bands : List ChronBand
  targetIndex : Nat
  wholeIndices : List Nat
  wholeTicks : List Int
  reducedIndices : List Nat
  reducedTicks : List Int
  needed : Bool
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String BandNecessityRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if request.bands.length ≤ 200 && request.wholeIndices.length ≤ 200 &&
        request.wholeTicks.length ≤ 200 && request.reducedIndices.length ≤ 200 &&
        request.reducedTicks.length ≤ 200 &&
        bandNecessityCheck request.bands request.targetIndex request.wholeIndices
          request.wholeTicks request.reducedIndices request.reducedTicks request.needed then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
