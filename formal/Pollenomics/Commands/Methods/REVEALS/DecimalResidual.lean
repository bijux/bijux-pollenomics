import Pollenomics.Methods.REVEALS.DecimalResidual

open Lean
open Pollenomics

structure DecimalResidualRequest where
  observed_num : Nat
  observed_den : Nat
  weight_num : Nat
  weight_total : Nat
  deriving FromJson

namespace Pollenomics.DecimalResidualCommand

def requestCheck (request : DecimalResidualRequest) : Bool :=
  decimalResidualCheck request.observed_num request.observed_den request.weight_num request.weight_total

def valid (request : DecimalResidualRequest) : Prop :=
  DecimalResidualValid request.observed_num request.observed_den request.weight_num request.weight_total

instance (request : DecimalResidualRequest) : Decidable (valid request) := by
  unfold valid
  infer_instance

def verdicts (requests : List DecimalResidualRequest) : List Bool := requests.map requestCheck

theorem verdict_exact (requests : List DecimalResidualRequest) (index : Nat)
    (request : DecimalResidualRequest) (input : requests[index]? = some request) :
    ((verdicts requests)[index]? = some true ↔ valid request) ∧
    ((verdicts requests)[index]? = some false ↔ ¬ valid request) := by
  simp [verdicts, List.getElem?_map, input, requestCheck, decimalResidualCheck, valid]

structure Response where
  kind : String
  verdicts : List Bool
  deriving ToJson

end Pollenomics.DecimalResidualCommand

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  match Json.parse input with
  | .ok (.arr items) =>
    if items.isEmpty || items.size > 256 then
      IO.println "rejected"
      return 1
    match (fromJson? (.arr items) : Except String (List DecimalResidualRequest)) with
    | .ok requests =>
      IO.println (Json.compress (toJson (Pollenomics.DecimalResidualCommand.Response.mk
        "decimal-residual-verdicts" (Pollenomics.DecimalResidualCommand.verdicts requests))))
      return 0
    | .error _ => IO.println "rejected"; return 1
  | .ok json =>
    match (fromJson? json : Except String DecimalResidualRequest) with
    | .ok request =>
      if Pollenomics.DecimalResidualCommand.requestCheck request then
        IO.println "decimal-residual-accepted"
        return 0
      else
        IO.println "rejected"
        return 1
    | .error _ => IO.println "rejected"; return 1
  | .error _ => IO.println "rejected"; return 1
