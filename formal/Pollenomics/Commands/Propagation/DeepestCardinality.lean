import Lean
import Pollenomics.Propagation.DeepestCardinality
open Lean Pollenomics.Deepest
structure Request where
  values : List Nat
  expected : List Nat
  minimum : Nat
  maximum : Nat
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String Request := do
    let json ← Json.parse raw
    fromJson? json
  match input with
  | .ok r =>
    if r.values.length ≤ 200 && r.expected.length ≤ 201 && boundedCheck r.values r.expected r.minimum r.maximum then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
