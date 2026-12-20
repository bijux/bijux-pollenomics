import Lean
import Pollenomics.Propagation.JointAgeScenarios

open Lean Pollenomics.JointAge

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let parsed : Except String Request := do
    let value ← Json.parse raw
    fromJson? value
  match parsed with
  | .ok request =>
      if requestCheck request then
        IO.println "accepted"
        return 0
      else
        IO.println "rejected"
        return 1
  | .error _ =>
      IO.println "rejected"
      return 1
