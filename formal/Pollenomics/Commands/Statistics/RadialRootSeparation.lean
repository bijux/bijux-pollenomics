import Lean
import Pollenomics.Statistics.RadialRootSeparation

open Lean Pollenomics.RadialRootEnclosure

structure Request where
  u1 : Int
  u2 : Int
  k : Int
  scale : Int
  lo1 : Int
  hi1 : Int
  lo2 : Int
  hi2 : Int
  un : Int
  ud : Int
  ln : Int
  ld : Int
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String Request := do
    let json ← Json.parse raw
    fromJson? json
  match input with
  | .ok request =>
    if checkComparisonCandidate request.u1 request.u2 request.k request.scale
        request.lo1 request.hi1 request.lo2 request.hi2 request.un request.ud
        request.ln request.ld then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
