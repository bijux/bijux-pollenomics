import Pollenomics.Data.KrageholmPanel

open Lean Pollenomics.KrageholmPanel

structure Request where
  owners : List Owner
  windows : List Window
  outside : Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if request.owners.length ≤ 1000 && check request.owners request.windows request.outside then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
