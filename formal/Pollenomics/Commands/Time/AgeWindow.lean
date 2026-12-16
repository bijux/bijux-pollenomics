import Pollenomics.Time.AgeDecision
import Pollenomics.Time.CanonicalInteger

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

namespace Pollenomics.PointWindowCommand

structure CanonicalPoint where
  numerator : Pollenomics.CanonicalInteger.Witness
  denominator : Pollenomics.CanonicalInteger.Witness
  lower : Pollenomics.CanonicalInteger.Witness
  upper : Pollenomics.CanonicalInteger.Witness
  deriving FromJson

def canonicalPointCheck (request : PointRequest) (witness : CanonicalPoint) : Bool :=
  Pollenomics.CanonicalInteger.check witness.numerator request.numerator &&
  Pollenomics.CanonicalInteger.check witness.denominator request.denominator &&
  Pollenomics.CanonicalInteger.check witness.lower request.lower &&
  Pollenomics.CanonicalInteger.check witness.upper request.upper

theorem canonicalPointCheck_sound (request : PointRequest) (witness : CanonicalPoint)
    (accepted : canonicalPointCheck request witness = true) :
    Pollenomics.CanonicalInteger.decode witness.numerator = request.numerator ∧
    Pollenomics.CanonicalInteger.decode witness.denominator = request.denominator ∧
    Pollenomics.CanonicalInteger.decode witness.lower = request.lower ∧
    Pollenomics.CanonicalInteger.decode witness.upper = request.upper := by
  simp only [canonicalPointCheck, Bool.and_eq_true] at accepted
  exact ⟨(Pollenomics.CanonicalInteger.check_sound _ _ accepted.1.1.1).1,
    (Pollenomics.CanonicalInteger.check_sound _ _ accepted.1.1.2).1,
    (Pollenomics.CanonicalInteger.check_sound _ _ accepted.1.2).1,
    (Pollenomics.CanonicalInteger.check_sound _ _ accepted.2).1⟩

def requestCheck (r : PointRequest) : Bool :=
  pointCheck r.numerator r.denominator r.lower r.upper r.selected

def batchCheck (requests : List PointRequest) : Bool := requests.all requestCheck

theorem batch_sound (requests : List PointRequest) (request : PointRequest)
    (member : request ∈ requests) (accepted : batchCheck requests = true) :
    0 < request.denominator ∧ request.lower < request.upper ∧
      (request.selected = true ↔ request.lower * request.denominator ≤ request.numerator ∧
        request.numerator < request.upper * request.denominator) ∧
      (request.selected = false ↔ request.numerator < request.lower * request.denominator ∨
        request.upper * request.denominator ≤ request.numerator) := by
  have checked : requestCheck request = true := (List.all_eq_true.mp accepted) request member
  exact pointCheck_sound request.numerator request.denominator request.lower request.upper request.selected checked

def canonicalBatchCheck (items : List (PointRequest × Option CanonicalPoint)) : Bool :=
  items.all fun item => match item.2 with
    | none => false
    | some witness => canonicalPointCheck item.1 witness && requestCheck item.1

theorem canonicalBatchCheck_sound
    (items : List (PointRequest × Option CanonicalPoint))
    (request : PointRequest) (witness : CanonicalPoint)
    (member : (request, some witness) ∈ items)
    (accepted : canonicalBatchCheck items = true) :
    Pollenomics.CanonicalInteger.decode witness.numerator = request.numerator ∧
    Pollenomics.CanonicalInteger.decode witness.denominator = request.denominator ∧
    Pollenomics.CanonicalInteger.decode witness.lower = request.lower ∧
    Pollenomics.CanonicalInteger.decode witness.upper = request.upper ∧
    0 < request.denominator ∧ request.lower < request.upper ∧
    (request.selected = true ↔ request.lower * request.denominator ≤ request.numerator ∧
      request.numerator < request.upper * request.denominator) ∧
    (request.selected = false ↔ request.numerator < request.lower * request.denominator ∨
      request.upper * request.denominator ≤ request.numerator) := by
  have checked := (List.all_eq_true.mp accepted) (request, some witness) member
  simp only [Bool.and_eq_true] at checked
  have canonical := canonicalPointCheck_sound request witness checked.1
  have point := pointCheck_sound request.numerator request.denominator request.lower
    request.upper request.selected checked.2
  exact ⟨canonical.1, canonical.2.1, canonical.2.2.1, canonical.2.2.2, point⟩

def decodeMember (json : Json) : Except String (PointRequest × Option CanonicalPoint) := do
  let branch ← branchOutput json
  if branch then throw "batch members cannot request branch output"
  let request ← fromJson? json
  match json.getObjVal? "canonical" with
  | .error _ => return (request, none)
  | .ok _ => return (request, some (← json.getObjValAs? CanonicalPoint "canonical"))

def single (json : Json) : IO UInt32 := do
  let decoded : Except String (PointRequest × Bool) := do
    if (json.getObjVal? "canonical").isOk then
      throw "canonical witnesses require batch mode"
    let request ← fromJson? json
    let branch ← branchOutput json
    return (request, branch)
  match decoded with
  | .ok (request, branch) =>
    match evaluate request.numerator request.denominator request.lower request.upper request.selected with
    | .selected => IO.println (if branch then "selected" else "accepted"); return 0
    | .excluded => IO.println (if branch then "excluded" else "accepted"); return 0
    | .rejected => IO.println "rejected"; return 1
  | .error _ => IO.println "rejected"; return 1

end Pollenomics.PointWindowCommand

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  match Json.parse input with
  | .ok (.arr items) =>
    if items.isEmpty || items.size > 256 then
      IO.println "rejected"
      return 1
    match items.toList.mapM Pollenomics.PointWindowCommand.decodeMember with
    | .ok items =>
      let requests := items.map Prod.fst
      let legacy := items.all (fun item => item.2.isNone)
      let canonical := Pollenomics.PointWindowCommand.canonicalBatchCheck items
      if canonical || (legacy && Pollenomics.PointWindowCommand.batchCheck requests) then
        IO.println (if canonical then "point-window-canonical-batch-accepted" else "point-window-batch-accepted")
        return 0
      else
        IO.println "rejected"
        return 1
    | .error _ => IO.println "rejected"; return 1
  | .ok json => Pollenomics.PointWindowCommand.single json
  | .error _ => IO.println "rejected"; return 1
