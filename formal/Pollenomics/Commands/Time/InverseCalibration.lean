import Pollenomics.Time.InverseCalibration

open Lean
open Pollenomics.InverseCalibration

structure Request where
  lower : Int
  upper : Int
  point : Int
  meanLower : Int
  meanUpper : Int
  meanOut : Int
  sigmaLower : Int
  sigmaUpper : Int
  sigmaOut : Int
  numerator : Int
  denominator : Int
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok r =>
    if check r.lower r.upper r.point r.meanLower r.meanUpper r.meanOut
        r.sigmaLower r.sigmaUpper r.sigmaOut r.numerator r.denominator then
      IO.println "inverse-branch-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
