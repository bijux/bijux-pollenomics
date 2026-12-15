import Lean
import Pollenomics.Statistics.PointwiseResidual

open Lean Pollenomics.RadialDiscriminant

structure Request where
  ax : Int
  ay : Int
  bx : Int
  by_ : Int
  x : Int
  y : Int
  scale : Int
  p : Int
  q : Int
  deriving FromJson

structure Residual where
  observed_num : Int
  observed_den : Int
  error_num : Int
  error_den : Int
  deriving FromJson

def valid (json : Json) : Bool :=
  match (fromJson? json : Except String Request) with
  | .error _ => false
  | .ok request =>
    let fields := ["observed_num", "observed_den", "error_num", "error_den"]
    if fields.any (fun name => (json.getObjVal? name).isOk) then
      match (fromJson? json : Except String Residual) with
      | .error _ => false
      | .ok residual => checkFieldResidual request.ax request.ay request.bx request.by_ request.x request.y
          request.scale request.p request.q residual.observed_num residual.observed_den
          residual.error_num residual.error_den
    else
      checkFieldCandidate request.ax request.ay request.bx request.by_ request.x request.y
        request.scale request.p request.q

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  match Json.parse raw with
  | .ok json =>
    if valid json then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
