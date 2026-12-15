import Pollenomics.Data.NativeRosterDelta
open Lean Pollenomics.NativeRosterDelta

namespace Pollenomics.NativeRosterDelta.Command
structure Request where
  rosters : List Roster
  deriving FromJson

def evaluate (request : Request) : Bool := request.rosters.all check

theorem evaluate_current (request : Request) (accepted : evaluate request = true)
    (roster : Roster) (member : roster ∈ request.rosters) (id : Nat) :
    id ∈ roster.current ↔ id ∈ roster.both ∨ id ∈ roster.currentOnly :=
  accepted_current_partition roster ((List.all_eq_true.mp accepted) roster member) id

theorem evaluate_frozen (request : Request) (accepted : evaluate request = true)
    (roster : Roster) (member : roster ∈ request.rosters) (id : Nat) :
    id ∈ roster.frozen ↔ id ∈ roster.both ∨ id ∈ roster.frozenOnly :=
  accepted_frozen_partition roster ((List.all_eq_true.mp accepted) roster member) id

def run : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if evaluate request then IO.println "native-roster-delta-accepted"; return 0
    else IO.println "rejected"; return 1
  | .error _ => IO.println "rejected"; return 1
end Pollenomics.NativeRosterDelta.Command

def main : IO UInt32 := Pollenomics.NativeRosterDelta.Command.run
