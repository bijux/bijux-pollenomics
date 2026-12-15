import Pollenomics.Statistics.ObservedRoundoff
open Lean Pollenomics.ObservedRoundoff

/-- Check a nonempty batch of host-supplied exact error certificates. -/
def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let parsed : Except String (List Certificate) := do
    let json ← Json.parse raw
    fromJson? json
  match parsed with
  | .ok requests =>
    if !requests.isEmpty && requests.all check then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
