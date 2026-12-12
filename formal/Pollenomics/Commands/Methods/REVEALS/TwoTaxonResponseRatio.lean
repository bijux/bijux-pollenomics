import Pollenomics.Methods.REVEALS.TwoTaxonResponseRatio

open Lean Pollenomics.TwoTaxonResponseRatio

structure Request where
  youngerFocal : Nat
  youngerOther : Nat
  olderFocal : Nat
  olderOther : Nat
  baselineNumerator : Nat
  baselineDenominator : Nat
  classification : Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if check request.youngerFocal request.youngerOther request.olderFocal request.olderOther
        request.baselineNumerator request.baselineDenominator request.classification then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
