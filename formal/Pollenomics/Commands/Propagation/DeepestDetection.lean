import Pollenomics.Propagation.DeepestWitness
import Pollenomics.Propagation.DeepestResolution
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

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String (Request × Option (List (List Bool)) × Option Resolution) := do
    let json ← Json.parse input
    let request ← fromJson? json
    let witnesses ← witnessInput json
    let resolution ← resolutionInput json
    return (request, witnesses, resolution)
  match decoded with
  | .ok (request, witnesses, resolution) =>
    let validWitnesses := match witnesses with
      | none => true
      | some rows => witnessBatchCheck (request.values.map decode) request.expected rows
    let validResolution := match resolution with
      | none => true
      | some item => resolutionCheck (request.values.map decode) item.reported item.unknown
    if check request.values request.expected && validWitnesses && validResolution then
      IO.println (match witnesses, resolution with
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
