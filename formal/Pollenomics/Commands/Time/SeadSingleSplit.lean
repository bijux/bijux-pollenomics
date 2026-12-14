import Pollenomics.Time.SeadSingleSplit

open Lean
open Pollenomics.SeadSingleSplit

structure Phase where
  lo : Nat
  hi : Nat
  selected : List Nat
  deriving FromJson

structure Site where
  roster : List (Nat × Nat × Nat)
  phases : List (Nat × Nat)
  targets : List Phase
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String (List Site) := do
    let json ← Json.parse raw
    fromJson? json
  match input with
  | .ok requests =>
    if requests.all (fun site => site.targets.all (fun target =>
      singleRosterCheck site.roster site.phases target.lo target.hi target.selected)) then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
