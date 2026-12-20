import Pollenomics.Statistics.GroupedSimplex

open Lean
open Pollenomics.GroupedSimplex

structure Request where
  groups : List DeclaredGroup
  axis : List Nat
  total : Nat
  witnesses : List GroupWitness
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if check request.groups request.axis request.total request.witnesses then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
