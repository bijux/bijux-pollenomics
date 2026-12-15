import Pollenomics.Time.SeadCoverageBounds
import Pollenomics.Time.SeadGroupedCredit

open Lean
open Pollenomics.SeadCoverageCredit
open Pollenomics.SeadCoverageBounds
open Pollenomics.SeadGroupedCredit

structure CreditRequest where
  roster : List (Nat × Nat × Nat)
  phases : List (Nat × Nat)
  denom : Nat
  reported : List Nat
  deriving FromJson

structure BoundsRequest where
  roster : List (Nat × Nat × Nat)
  phases : List (Nat × Nat)
  denom : Nat
  reported : List Nat
  lower : List Nat
  upper : List Nat
  deriving FromJson

structure GroupedRequest where
  roster : List (Nat × Nat × Nat)
  phases : List (Nat × Nat)
  denom : Nat
  reported : List Nat
  totals : List Nat
  groups : List Group
  deriving FromJson

structure GroupedBatch where
  mode : String
  requests : List GroupedRequest
  deriving FromJson

structure BoundsBatch where
  mode : String
  requests : List BoundsRequest
  deriving FromJson

def accepted (ok : Bool) : IO UInt32 := do
  if ok then
    IO.println "accepted"
    return 0
  else
    IO.println "rejected"
    return 1

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  match Json.parse raw with
  | .error _ => accepted false
  | .ok json =>
    match json with
    | .arr _ =>
      match (fromJson? json : Except String (List CreditRequest)) with
      | .error _ => accepted false
      | .ok requests => accepted (requests.all (fun r => sourceCreditCheck r.roster r.phases r.denom r.reported))
    | .obj _ =>
      match json.getObjValAs? String "mode" with
      | .ok "grouped" =>
        match (fromJson? json : Except String GroupedBatch) with
        | .error _ => accepted false
        | .ok batch => accepted (batch.requests.all (fun r =>
            groupedCheck r.roster r.phases r.denom r.reported r.totals r.groups))
      | .ok "bounds" =>
        match (fromJson? json : Except String BoundsBatch) with
        | .error _ => accepted false
        | .ok batch => accepted (batch.requests.all (fun r =>
            sourceBoundsCheck r.roster r.phases r.denom r.reported r.lower r.upper))
      | _ => accepted false
    | _ => accepted false
