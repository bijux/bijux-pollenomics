import Pollenomics.Propagation.DeepestWitness
import Pollenomics.Propagation.DeepestResolution
import Pollenomics.Propagation.DeepestResolutionAction
open Lean Pollenomics.Deepest
structure Request where
  values : List Nat
  expected : List Nat
  deriving FromJson

def witnessInput (json : Json) : Except String (Option (List (List Bool))) := do
  match json.getObjVal? "witnesses" with
  | .error _ => return none
  | .ok _ =>
    let witnesses ← json.getObjValAs? (List (List Bool)) "witnesses"
    return some witnesses

structure Resolution where
  reported : Option Nat
  unknown : Nat
  deriving FromJson

def resolutionInput (json : Json) : Except String (Option Resolution) := do
  match json.getObjVal? "resolution" with
  | .error _ => return none
  | .ok _ =>
    let resolution ← json.getObjValAs? Resolution "resolution"
    return some resolution

def indicesInput (json : Json) : Except String (Option (List Nat)) := do
  match json.getObjVal? "resolutionIndices" with
  | .error _ => return none
  | .ok _ =>
    let indices ← json.getObjValAs? (List Nat) "resolutionIndices"
    return some indices

def single (input : String) : IO UInt32 := do
  let decoded : Except String (Request × Option (List (List Bool)) × Option Resolution × Option (List Nat)) := do
    let json ← Json.parse input
    let request ← fromJson? json
    let witnesses ← witnessInput json
    let resolution ← resolutionInput json
    let indices ← indicesInput json
    return (request, witnesses, resolution, indices)
  match decoded with
  | .ok (request, witnesses, resolution, indices) =>
    let validWitnesses := match witnesses with
      | none => true
      | some rows => witnessBatchCheck (request.values.map decode) request.expected rows
    let validResolution := match resolution with
      | none => true
      | some item => resolutionCheck (request.values.map decode) item.reported item.unknown
    let validIndices := match indices with
      | none => true
      | some rows => indicesCheck (request.values.map decode) rows
    if check request.values request.expected && validWitnesses && validResolution && validIndices then
      IO.println (if indices.isSome then
        if witnesses.isSome && resolution.isSome then "complete-resolution-accepted" else "indices-accepted"
      else match witnesses, resolution with
        | none, none => "accepted"
        | some _, none => "witnesses-accepted"
        | none, some _ => "resolution-accepted"
        | some _, some _ => "witnesses-and-resolution-accepted")
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1

namespace Pollenomics.Deepest.DetectionCommand

/-- A batch member must carry all source-result witnesses and resolution evidence. -/
structure CompleteRequest where
  values : List Nat
  expected : List Nat
  witnesses : List (List Bool)
  resolution : Resolution
  resolutionIndices : List Nat
  deriving FromJson

def completeCheck (r : CompleteRequest) : Bool :=
  check r.values r.expected &&
  witnessBatchCheck (r.values.map decode) r.expected r.witnesses &&
  resolutionCheck (r.values.map decode) r.resolution.reported r.resolution.unknown &&
  indicesCheck (r.values.map decode) r.resolutionIndices

theorem completeCheck_sound (r : CompleteRequest) (accepted : completeCheck r = true) :
    check r.values r.expected = true ∧
    witnessBatchCheck (r.values.map decode) r.expected r.witnesses = true ∧
    resolutionCheck (r.values.map decode) r.resolution.reported r.resolution.unknown = true ∧
    indicesCheck (r.values.map decode) r.resolutionIndices = true := by
  simp only [completeCheck, Bool.and_eq_true] at accepted
  exact ⟨accepted.1.1.1, accepted.1.1.2, accepted.1.2, accepted.2⟩

def completeBatchCheck (requests : List CompleteRequest) : Bool :=
  !requests.isEmpty && decide (requests.length ≤ 1024) && requests.all completeCheck

theorem completeBatchCheck_sound (requests : List CompleteRequest) (request : CompleteRequest)
    (accepted : completeBatchCheck requests = true) (member : request ∈ requests) :
    check request.values request.expected = true ∧
    witnessBatchCheck (request.values.map decode) request.expected request.witnesses = true ∧
    resolutionCheck (request.values.map decode) request.resolution.reported request.resolution.unknown = true ∧
    indicesCheck (request.values.map decode) request.resolutionIndices = true := by
  simp only [completeBatchCheck, Bool.and_eq_true] at accepted
  exact completeCheck_sound request ((List.all_eq_true.mp accepted.2) request member)

theorem completeBatch_witness (requests : List CompleteRequest) (request : CompleteRequest)
    (accepted : completeBatchCheck requests = true) (member : request ∈ requests)
    (index : Nat) (candidate : index ∈ request.expected) :
    ∃ values ∈ request.witnesses, Completion (request.values.map decode) values ∧
      first values = (if index = request.values.length then none else some index) := by
  have checked := (completeBatchCheck_sound requests request accepted member).2.1
  simpa using witnessBatchCheck_sound (request.values.map decode) request.expected request.witnesses index checked candidate

theorem completeBatch_resolution (requests : List CompleteRequest) (request : CompleteRequest)
    (accepted : completeBatchCheck requests = true) (member : request ∈ requests)
    (index : Nat) (reported : request.resolution.reported = some index) :
    possibilities (request.values.map decode) = [some index] ↔ request.resolution.unknown = 0 := by
  have checked := (completeBatchCheck_sound requests request accepted member).2.2.1
  rw [reported] at checked
  exact resolutionCheck_unique (request.values.map decode) index request.resolution.unknown checked

theorem completeBatch_indices (requests : List CompleteRequest) (request : CompleteRequest)
    (accepted : completeBatchCheck requests = true) (member : request ∈ requests)
    (index : Nat) (relevant : index ∈ request.resolutionIndices) :
    firstReported (resolvePositive (request.values.map decode) index) = some index ∧
      firstReported (resolveZero (request.values.map decode) index) = firstReported (request.values.map decode) ∧
      unknownBefore (resolveZero (request.values.map decode) index) + 1 = unknownBefore (request.values.map decode) := by
  exact indicesCheck_resolution (request.values.map decode) request.resolutionIndices index
    (completeBatchCheck_sound requests request accepted member).2.2.2 relevant

def decodeComplete (json : Json) : Except String CompleteRequest := do
  let resolution ← json.getObjVal? "resolution"
  let _ ← resolution.getObjVal? "reported"
  fromJson? json

end Pollenomics.Deepest.DetectionCommand

open Pollenomics.Deepest.DetectionCommand

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  match Json.parse input with
  | .ok (.arr rows) =>
    match rows.toList.mapM decodeComplete with
    | .ok requests =>
      if completeBatchCheck requests then
        IO.println "complete-resolution-batch-accepted"
        return 0
      else
        IO.println "rejected"
        return 1
    | .error _ => IO.println "rejected"; return 1
  | _ => single input
