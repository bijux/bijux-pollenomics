import Lean
import Pollenomics.Statistics.AngularMask
open Lean Pollenomics.AngularMask

structure Request where
  sectors : List Sector
  mass : Int
  threshold : Int
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String (List Request) := do
    let json ← Json.parse raw
    fromJson? json
  match input with
  | .ok requests =>
    if requests.length = 2 && requests.all (fun r => r.sectors.length ≤ 1024 && check r.sectors r.mass r.threshold) then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
