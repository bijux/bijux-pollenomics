import Pollenomics.Time.SeadCommonSupport

open Lean
open Pollenomics.SeadCommonSupport

structure IntersectionRequest where
  left : List (Nat × Nat)
  right : List (Nat × Nat)
  reported : List (Nat × Nat)
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String (List IntersectionRequest) := do
    let json ← Json.parse raw
    fromJson? json
  match input with
  | .ok requests =>
    if !requests.isEmpty && requests.all (fun request => intersectionCheck request.left request.right request.reported) then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
