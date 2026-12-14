import Pollenomics.Time.SeadPhaseSplit

open Lean
open Pollenomics.SeadPhaseSplit

structure Target where
  lo : Nat
  hi : Nat
  hasSplit : Bool
  best : Nat
  left : Nat
  missing : Nat
  right : Nat
  deriving FromJson

structure SiteRequest where
  roster : List (Nat × Nat × Nat)
  phases : List (Nat × Nat)
  targets : List Target
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String (List SiteRequest) := do
    let json ← Json.parse raw
    fromJson? json
  match input with
  | .ok requests =>
    if requests.all (fun site => site.targets.all (fun target =>
      if target.hasSplit then
        sourceSplitCheck site.roster site.phases target.lo target.hi target.best
          target.left target.missing target.right
      else sourceNoSplitCheck site.roster site.phases target.lo target.hi)) then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
