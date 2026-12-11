import Pollenomics.Time.MarginalWindow

open Lean
open Pollenomics

structure MarginalRequest where
  young : Int
  old : Int
  denominator : Nat
  lower : Int
  upper : Int
  overlap : Bool
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String MarginalRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if marginalWindowCheck request.young request.old request.denominator request.lower
        request.upper request.overlap then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
