import Pollenomics.Time.SeadCoverNecessity

open Lean
open Pollenomics.SeadCoverNecessity
open Pollenomics.SeadClaimCover

structure NecessityRequest where
  roster : List Claim
  removed : Nat
  baseSelected : List (Nat × Nat)
  basePhases : List (Nat × Nat)
  baseWitnesses : List Nat
  alternative : List Claim
  altPhases : List (Nat × Nat)
  altWitnesses : List Nat
  mode : Nat
  tick : Nat
  deriving FromJson

def checkRequest (r : NecessityRequest) : Bool :=
  decide ((r.roster.map Prod.fst).Nodup) && decide (r.removed ∈ r.roster.map Prod.fst) &&
  decide ((r.alternative.map Prod.fst).Nodup) &&
  r.alternative.all (fun claim => decide (claim ∈ remaining r.roster r.removed)) &&
  match r.mode with
  | 0 => strictCheck r.roster r.removed r.baseSelected r.basePhases r.baseWitnesses
      (r.alternative.map Prod.snd) r.altPhases r.altWitnesses
  | 1 => coverCheck (r.roster.map Prod.snd) r.baseSelected r.basePhases r.baseWitnesses &&
      coverCheck ((remaining r.roster r.removed).map Prod.snd) (r.alternative.map Prod.snd)
        r.altPhases r.altWitnesses && exclusiveCheck r.roster r.removed r.tick
  | 2 => optionalCheck r.roster r.alternative r.removed r.baseSelected r.basePhases
      r.baseWitnesses r.altWitnesses
  | _ => false

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String (List NecessityRequest) := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok requests =>
    if !requests.isEmpty && requests.all checkRequest then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
