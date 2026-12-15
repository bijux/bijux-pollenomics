import Pollenomics.Time.AgeDecision

open Lean Pollenomics.AgeDecision

structure PointRequest where
  numerator : Int
  denominator : Nat
  lower : Int
  upper : Int
  selected : Bool
  deriving FromJson

/-- Decode an optional output format without treating malformed values as absent. -/
def branchOutput (json : Json) : Except String Bool := do
  match json.getObjVal? "output" with
  | .error _ => return false
  | .ok _ =>
    let output ← json.getObjValAs? String "output"
    if output == "branch" then return true else throw "unsupported output format"

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String (PointRequest × Bool) := do
    let json ← Json.parse input
    let request ← fromJson? json
    let branch ← branchOutput json
    return (request, branch)
  match decoded with
  | .ok (request, branch) =>
    match evaluate request.numerator request.denominator request.lower request.upper request.selected with
    | .selected =>
      IO.println (if branch then "selected" else "accepted")
      return 0
    | .excluded =>
      IO.println (if branch then "excluded" else "accepted")
      return 0
    | .rejected =>
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
