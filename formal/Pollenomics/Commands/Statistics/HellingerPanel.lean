import Pollenomics.Statistics.HellingerPanel

open Lean Pollenomics.HellingerPanel

structure PanelRequest where
  scale : Nat
  terms : List Pollenomics.HellingerPanel.Term
  numerator : Nat
  denominator : Nat
  deriving FromJson

def withinLimit (request : PanelRequest) : Bool :=
  request.scale ≤ 1000000000 && request.numerator ≤ 1000000000 &&
  request.denominator ≤ 1000000000 && request.terms.length ≤ 64 &&
  request.terms.all (fun row => row.weight ≤ 1000000000 && row.panelRoot ≤ 1000000000 &&
    row.oldA ≤ 1000000000 && row.oldB ≤ 1000000000 &&
    row.newA ≤ 1000000000 && row.newB ≤ 1000000000)

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let parsed : Except String PanelRequest := do
    let json ← Json.parse raw
    fromJson? json
  match parsed with
  | .ok r =>
    if withinLimit r && checkShare r.scale r.terms r.numerator r.denominator then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
