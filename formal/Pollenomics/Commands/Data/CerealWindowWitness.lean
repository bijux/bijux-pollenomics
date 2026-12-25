import Pollenomics.Data.CerealWindowWitness

open Lean Pollenomics.CerealWindowWitness

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if !(decide (boundariesValid request ∧ rosterValid request)) then
      IO.println "rejected"
      return 1
    else if !(hasPair request.observations) then
      IO.println "no-pair-in-roster"
      return 2
    else if check request then
      IO.println "cereal-window-witness-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
