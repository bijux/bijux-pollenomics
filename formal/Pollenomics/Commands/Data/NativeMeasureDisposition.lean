import Pollenomics.Data.NativeMeasureDisposition

open Lean Pollenomics.NativeMeasureDisposition

structure Request where
  rows : List Record
  categories : List Nat
  counts : List Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if check request.rows request.categories request.counts then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
