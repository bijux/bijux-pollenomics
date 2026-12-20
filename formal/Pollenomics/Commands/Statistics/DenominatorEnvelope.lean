import Pollenomics.Statistics.DenominatorEnvelope

open Lean
open Pollenomics.DenominatorEnvelope

structure Request where
  kind : String
  proof : Option PassRequest
  witness : Option FailRequest
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    match request.kind, request.proof, request.witness with
    | "all-pass", some proof, none =>
      if passCheck proof then
        IO.println "all-subsets-accepted"
        return 0
      else
        IO.println "rejected"
        return 1
    | "counterexample", none, some witness =>
      if failCheck witness then
        IO.println "subset-witness-accepted"
        return 0
      else
        IO.println "rejected"
        return 1
    | _, _, _ =>
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
