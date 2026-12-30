import Pollenomics.Time.SeadCapturePosture

open Lean
open Pollenomics.SeadCapturePosture

structure CaptureRequest where
  numeric : Nat
  dating : Nat
  relative : Nat
  entityAge : Nat
  geochronology : Nat
  dendro : Nat
  reported : Bool
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String (List CaptureRequest) := do
    let json ← Json.parse raw
    fromJson? json
  match input with
  | .ok requests =>
    if requests.all (fun r => captured r.numeric r.dating r.relative r.entityAge r.geochronology r.dendro == r.reported) then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
