import Pollenomics.Data.HydeTrajectories

open Lean Pollenomics.HydeTrajectories

structure Request where
  rows : List (Row Int)
  scenario : Nat
  budget : Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if request.rows.length = 7 && request.scenario < 3 && request.budget ≤ 6 &&
        request.rows.all (fun row => row.values.length = 3 && row.values.all (· ≥ 0)) then
      IO.println ((toJson (solve [0, 1, 2] request.rows request.scenario request.budget)).compress)
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
