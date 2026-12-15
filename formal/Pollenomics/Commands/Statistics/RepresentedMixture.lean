import Pollenomics.Statistics.RepresentedMixture

open Lean Pollenomics.RepresentedMixture

structure MixtureRequest where
  terms : List Pollenomics.RepresentedMixture.Term
  weightScale : Nat
  valueScale : Nat
  denominatorNum : Nat
  denominatorDen : Nat
  resultNum : Nat
  resultDen : Nat
  toleranceNum : Nat
  toleranceDen : Nat
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let parsed : Except String (List MixtureRequest) := do
    let json ← Json.parse raw
    fromJson? json
  match parsed with
  | .ok requests =>
    if !requests.isEmpty && requests.all (fun r =>
        check r.terms r.weightScale r.valueScale r.denominatorNum r.denominatorDen
          r.resultNum r.resultDen r.toleranceNum r.toleranceDen) then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
