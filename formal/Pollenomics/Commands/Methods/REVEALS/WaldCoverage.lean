import Pollenomics.Methods.REVEALS.WaldCoverage

open Lean Pollenomics.WaldCoverage

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  if input.length > 32768 then
    IO.println "rejected"
    return 1
  let checked : Except String Bool := do
    let json ← Json.parse input
    let rare : ZeroRequest ← json.getObjValAs? ZeroRequest "zero"
    let moment : MomentRequest ← json.getObjValAs? MomentRequest "moment"
    pure (zeroCheck rare && momentCheck moment)
  match checked with
  | .ok true =>
    IO.println "accepted"
    return 0
  | _ =>
    IO.println "rejected"
    return 1
