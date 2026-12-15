import Pollenomics.Propagation.DeepestWitness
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

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String (Request × Option (List (List Bool))) := do
    let json ← Json.parse input
    let request ← fromJson? json
    let witnesses ← witnessInput json
    return (request, witnesses)
  match decoded with
  | .ok (request, witnesses) =>
    let validWitnesses := match witnesses with
      | none => true
      | some rows => witnessBatchCheck (request.values.map decode) request.expected rows
    if check request.values request.expected && validWitnesses then
      IO.println (match witnesses with | none => "accepted" | some _ => "witnesses-accepted")
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
