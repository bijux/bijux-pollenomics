import Pollenomics.Data.Disposition

open Lean Pollenomics.Disposition

structure Request where
  source : List Record
  observed : List Entry
  claimed : List Nat
  deriving FromJson

structure PriorityClaim where
  swapped : List Entry
  alternate : List Nat
  overlap : List Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String (Request × Option PriorityClaim) := do
    let json ← Json.parse input
    let request ← fromJson? json
    let priority ← match json.getObjVal? "priority" with
      | .error _ => pure none
      | .ok _ => some <$> json.getObjValAs? PriorityClaim "priority"
    pure (request, priority)
  match decoded with
  | .ok (request, none) =>
    if check request.source request.observed request.claimed then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .ok (request, some priority) =>
    if priorityCheck request.source request.observed priority.swapped request.claimed priority.alternate priority.overlap then
      IO.println "priority-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
