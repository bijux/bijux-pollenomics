import Pollenomics.Methods.LOVE.RegionalCorrection

open Lean
open Pollenomics

structure RegionalCorrectionRequest where
  terms : List Nat
  numerator : Nat
  denominator : Nat
  result : Nat
  resultDen : Nat
  deriving FromJson

structure RegionalSignedRequest where
  entries : List LoveSignedPanel.Entry
  total : Int
  regionSum : Int
  regionDen : Int
  deriving FromJson

structure RegionalFactorRequest where
  axis : List String
  factors : List RegionalCorrectionFactor
  denominator : Nat
  deriving FromJson

def requestAccepted (json : Json) : Except String Bool := do
  match json.getObjVal? "source_panel" with
  | .ok panel =>
    let request : RegionalFactorRequest ← fromJson? panel
    return regionalCorrectionFactorsCheck request.axis request.factors request.denominator
  | .error _ => match json.getObjVal? "source_signed_panel" with
    | .ok panel =>
      let request ← panel.getObjValAs? RegionalFactorRequest "source"
      let signed ← panel.getObjValAs? RegionalSignedRequest "signed"
      return regionalCorrectionSignedPanelCheck request.axis request.factors request.denominator
        signed.entries signed.total signed.regionSum signed.regionDen
    | .error _ =>
      let request : RegionalCorrectionRequest ← fromJson? json
      return regionalCorrectionCheck request.terms request.numerator request.denominator
        request.result request.resultDen

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  match (Json.parse input >>= requestAccepted) with
  | .ok true =>
    IO.println "accepted"
    return 0
  | _ =>
    IO.println "rejected"
    return 1
