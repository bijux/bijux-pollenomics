import Pollenomics.Methods.LOVE.DrawAccounting

open Lean
open Pollenomics

structure LoveDrawAccountingRequest where
  statuses : List Nat
  supported : Bool
  attempted : Nat
  valid : Nat
  zero : Nat
  nonfinite : Nat
  failed : Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String LoveDrawAccountingRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if loveDrawAccountingCheck request.statuses request.supported request.attempted request.valid request.zero request.nonfinite request.failed then
      IO.println "love-accounting-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
