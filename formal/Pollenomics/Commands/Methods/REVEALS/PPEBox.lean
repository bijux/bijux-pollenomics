import Pollenomics.Methods.REVEALS.PPEBox

open Lean Pollenomics

namespace Pollenomics.PPEBoxCommand

/-- Verdicts retain input order and use the same check as the single request. -/
def verdicts (requests : List PPEBoxRequest) : List Bool := requests.map ppeBoxCheck

theorem verdict_at (requests : List PPEBoxRequest) (index : Nat) (request : PPEBoxRequest)
    (input : requests[index]? = some request) :
    (verdicts requests)[index]? = some (ppeBoxCheck request) := by
  simp [verdicts, List.getElem?_map, input]

theorem accepted_relation (requests : List PPEBoxRequest) (index : Nat) (request : PPEBoxRequest)
    (input : requests[index]? = some request) (accepted : (verdicts requests)[index]? = some true) :
    PPEBoxRelation request := by
  have matched := verdict_at requests index request input
  rw [accepted] at matched
  have checked : ppeBoxCheck request = true := by simpa using matched.symm
  exact of_decide_eq_true checked

theorem verdict_exact (requests : List PPEBoxRequest) (index : Nat) (request : PPEBoxRequest)
    (input : requests[index]? = some request) :
    ((verdicts requests)[index]? = some true ↔ PPEBoxRelation request) ∧
    ((verdicts requests)[index]? = some false ↔ ¬ PPEBoxRelation request) := by
  simp [verdicts, List.getElem?_map, input, ppeBoxCheck]

structure VerdictResponse where
  kind : String
  verdicts : List Bool
  deriving ToJson

def single (json : Json) : IO UInt32 := do
  match (fromJson? json : Except String PPEBoxRequest) with
  | .ok request =>
    if ppeBoxCheck request then
      IO.println "ppe-box-accepted"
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
    match (fromJson? (.arr items) : Except String (List PPEBoxRequest)) with
    | .ok requests =>
      IO.println (Json.compress (toJson (VerdictResponse.mk "ppe-box-verdicts" (verdicts requests))))
      return 0
    | .error _ => IO.println "rejected"; return 1
  | .ok json => single json
  | .error _ => IO.println "rejected"; return 1

end Pollenomics.PPEBoxCommand

def main : IO UInt32 := Pollenomics.PPEBoxCommand.main
