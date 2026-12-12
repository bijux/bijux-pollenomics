import Pollenomics.Methods.REVEALS.TwoTaxonRelabel

open Lean Pollenomics.TwoTaxonRelabel

structure Request where
  youngerFocal : Nat
  youngerOther : Nat
  olderFocal : Nat
  olderOther : Nat
  budget : Nat
  youngerShift : Int
  olderShift : Int
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if request.budget ≤ 128 && minimumCheck request.youngerFocal request.youngerOther
        request.olderFocal request.olderOther request.budget request.youngerShift
        request.olderShift then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
