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

/-- Evaluate either a pointwise request or its complete residual certificate. -/
def evaluate (request : Request) (residual : Option Residual) : Bool :=
  match residual with
  | .none => checkFieldCandidate request.ax request.ay request.bx request.by_ request.x request.y
      request.scale request.p request.q
  | .some evidence => checkFieldResidual request.ax request.ay request.bx request.by_ request.x request.y
      request.scale request.p request.q evidence.observed_num evidence.observed_den
      evidence.error_num evidence.error_den

/-- The accepted typed residual branch implies its exact proved contract. -/
theorem evaluateResidual_sound (request : Request) (residual : Residual)
    (accepted : evaluate request (.some residual) = true) :
    0 < request.q ∧ 0 ≤ request.p ∧ request.p ≤ request.q ∧
    0 < residual.observed_den ∧ 0 < residual.error_den ∧ 0 ≤ residual.error_num ∧
    residual.error_num*request.q*residual.observed_den =
      (Int.natAbs (request.p*residual.observed_den-residual.observed_num*request.q) : Int)*residual.error_den := by
  exact checkFieldResidual_sound _ _ _ _ _ _ _ _ _ _ _ _ _ accepted

/-- The accepted typed pointwise branch implies its own field contract. -/
theorem evaluatePointwise_sound (request : Request)
    (accepted : evaluate request .none = true) :
    0 < request.q ∧ 0 ≤ request.p ∧ request.p ≤ request.q ∧
    0 < squaredDistance request.ax request.ay request.x request.y request.scale +
      squaredDistance request.bx request.by_ request.x request.y request.scale := by
  exact checkFieldCandidate_sound _ _ _ _ _ _ _ _ _ accepted

/-- Decode the selected request form; partial residual forms refuse. -/
def valid (json : Json) : Bool :=
  match (fromJson? json : Except String Request) with
  | .error _ => false
  | .ok request =>
    let fields := ["observed_num", "observed_den", "error_num", "error_den"]
    if fields.any (fun name => (json.getObjVal? name).isOk) then
      match (fromJson? json : Except String Residual) with
      | .error _ => false
      | .ok residual => evaluate request (.some residual)
    else evaluate request .none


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
