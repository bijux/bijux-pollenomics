import Pollenomics.Data.Binary64

open Lean

structure Binary64Request where
  bits : Nat
  numerator : Int
  denominator : Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let requests : Except String (List Binary64Request) := do
    let json ← Json.parse input
    fromJson? json
  match requests with
  | .ok values =>
    if !values.isEmpty && values.all (fun value => Pollenomics.Binary64.check value.bits value.numerator value.denominator) then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
