import Lean
import Pollenomics.Statistics.SharedProductivity

open Lean Pollenomics.SharedProductivity

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let parsed : Except String Certificate := do
    let value ← Json.parse raw
    fromJson? value
  match parsed with
  | .ok certificate =>
      if check certificate then
        IO.println "accepted"
        return 0
      else
        IO.println "rejected"
        return 1
  | .error _ =>
      IO.println "rejected"
      return 1
