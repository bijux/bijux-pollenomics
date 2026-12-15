import Lean
import Pollenomics.Statistics.RadialFieldOrder

open Lean Pollenomics.RadialFieldOrder

structure Request where
  ax : Int
  ay : Int
  bx : Int
  by_ : Int
  r1 : Int
  r2 : Int
  scale : Int
  lo1 : Int
  hi1 : Int
  lo2 : Int
  hi2 : Int
  un : Int
  ud : Int
  ln : Int
  ld : Int
  p1 : Int
  q1 : Int
  p2 : Int
  q2 : Int
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String Request := do
    let json ← Json.parse raw
    fromJson? json
  match input with
  | .ok request =>
    if checkMeanBounds request.ax request.ay request.bx request.by_ request.r1 request.r2 request.scale request.lo1 request.hi1 request.lo2 request.hi2 request.un request.ud request.ln request.ld request.p1 request.q1 request.p2 request.q2 then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
