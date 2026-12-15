import Pollenomics.Time.PersistenceSeparation
open Lean Pollenomics.PersistenceSeparation

namespace Pollenomics.PersistenceSeparation.Command

structure Request where
  rows : List Row
  deriving FromJson

def evaluate (request : Request) : Bool := request.rows.all check

theorem evaluate_row (request : Request) (accepted : evaluate request = true)
    (row : Row) (member : row ∈ request.rows) :
    row.targetSite = row.olderSite ∧ row.targetBin < row.olderBin ∧
      row.targetSite ∉ row.trainingSites :=
  accepted_separation row ((List.all_eq_true.mp accepted) row member)

def run : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if evaluate request then IO.println "persistence-separation-accepted"; return 0
    else IO.println "rejected"; return 1
  | .error _ => IO.println "rejected"; return 1

end Pollenomics.PersistenceSeparation.Command

def main : IO UInt32 := Pollenomics.PersistenceSeparation.Command.run
