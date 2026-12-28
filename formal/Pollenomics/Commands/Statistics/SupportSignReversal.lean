import Pollenomics.Statistics.SupportSignReversal

open Lean Pollenomics.SupportSignReversal

structure Request where
  rows : List Comparison
  enclosures : Option (List EnclosedComparison) := none
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if check request.rows && (request.enclosures.map checkEnclosures).getD true then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
