import Lean
import Pollenomics.Statistics.RadialMonotonicity

open Lean Pollenomics.RadialMonotonicity

structure Request where
  r1 : Int
  r2 : Int
  dot : Int
  s1 : Int
  s2 : Int
  k : Int
  n1 : Int
  d1 : Int
  n2 : Int
  d2 : Int
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String Request := do
    let json ← Json.parse raw
    fromJson? json
  match input with
  | .ok request =>
    if check_candidate request.r1 request.r2 request.dot request.s1 request.s2 request.k
        request.n1 request.d1 request.n2 request.d2 then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
