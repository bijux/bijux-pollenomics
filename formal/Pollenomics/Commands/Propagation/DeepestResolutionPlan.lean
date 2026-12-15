import Pollenomics.Propagation.DeepestResolutionPlan
open Lean Pollenomics.Deepest

namespace Pollenomics.Deepest.PlanCommand

structure PlanRequest where
  values : List Nat
  mask : List Bool
  remaining : Nat
  reported : Option Nat
  deriving FromJson

def validPlan (r : PlanRequest) : Bool :=
  r.values.all (fun value => value ≤ 2) &&
    firstReported (r.values.map decode) == r.reported &&
    planCheck (r.values.map decode) r.mask r.remaining

theorem validPlan_sound (r : PlanRequest) (accepted : validPlan r = true) :
    r.values.all (fun value => value ≤ 2) = true ∧
      firstReported (r.values.map decode) = r.reported ∧
      r.mask.length = r.values.length ∧
      pendingCount (r.values.map decode) r.mask = r.remaining := by
  simp only [validPlan, Bool.and_eq_true, beq_iff_eq] at accepted
  obtain ⟨length, count⟩ := planCheck_sound (r.values.map decode) r.mask r.remaining accepted.2
  exact ⟨accepted.1.1, accepted.1.2, by simpa using length, count⟩

theorem validPlan_unique (r : PlanRequest) (index : Nat)
    (accepted : validPlan r = true) (reported : r.reported = some index) :
    (possibilities (resolveSelected (r.values.map decode) r.mask) = [some index] ↔ r.remaining = 0) ∧
      (r.remaining = 0 ↔ everyEarlierSelected (r.values.map decode) r.mask) := by
  obtain ⟨_, found, _, count⟩ := validPlan_sound r accepted
  rw [reported] at found
  constructor
  · rw [← count]
    exact selected_unique_iff (r.values.map decode) r.mask index found
  · rw [← count]
    exact pending_zero_iff_selected (r.values.map decode) r.mask

def run : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String PlanRequest := do
    let json ← Json.parse input
    let _ ← json.getObjVal? "reported"
    fromJson? json
  match decoded with
  | .ok request =>
    if validPlan request then IO.println "accepted"; return 0
    else IO.println "rejected"; return 1
  | .error _ => IO.println "rejected"; return 1

end Pollenomics.Deepest.PlanCommand

def main : IO UInt32 := Pollenomics.Deepest.PlanCommand.run
