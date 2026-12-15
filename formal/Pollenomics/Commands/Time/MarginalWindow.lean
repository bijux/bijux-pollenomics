import Pollenomics.Time.MarginalWindow

open Lean Pollenomics

structure MarginalRequest where
  young : Int
  old : Int
  denominator : Nat
  lower : Int
  upper : Int
  overlap : Bool
  deriving FromJson

namespace Pollenomics.MarginalWindowCommand

def valid (r : MarginalRequest) : Prop :=
  MarginalWindowValid r.young r.old r.denominator r.lower r.upper r.overlap

instance (r : MarginalRequest) : Decidable (valid r) := by
  unfold valid
  infer_instance

def verdicts (requests : List MarginalRequest) : List Bool := requests.map fun r =>
  marginalWindowCheck r.young r.old r.denominator r.lower r.upper r.overlap

theorem verdict_exact (requests : List MarginalRequest) (index : Nat) (request : MarginalRequest)
    (input : requests[index]? = some request) :
    ((verdicts requests)[index]? = some true ↔ valid request) ∧
    ((verdicts requests)[index]? = some false ↔ ¬ valid request) := by
  simp [verdicts, List.getElem?_map, input, marginalWindowCheck, valid]

structure Response where
  kind : String
  verdicts : List Bool
  deriving ToJson

def single (json : Json) : IO UInt32 := do
  match (fromJson? json : Except String MarginalRequest) with
  | .ok request =>
    if marginalWindowCheck request.young request.old request.denominator request.lower
        request.upper request.overlap then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ => IO.println "rejected"; return 1

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  match Json.parse input with
  | .ok (.arr items) =>
    if items.isEmpty || items.size > 256 then
      IO.println "rejected"
      return 1
    match (fromJson? (.arr items) : Except String (List MarginalRequest)) with
    | .ok requests =>
      IO.println (Json.compress (toJson (Response.mk "marginal-window-verdicts" (verdicts requests))))
      return 0
    | .error _ => IO.println "rejected"; return 1
  | .ok json => single json
  | .error _ => IO.println "rejected"; return 1

end Pollenomics.MarginalWindowCommand

def main : IO UInt32 := Pollenomics.MarginalWindowCommand.main
