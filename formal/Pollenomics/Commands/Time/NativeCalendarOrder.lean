import Pollenomics.Time.NativeCalendarOrder

open Lean Pollenomics

structure Request where
  system : Nat
  scale : Nat
  first : Int
  last : Int
  reported : String
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if nativeCalendarOrderCheck request.system request.scale request.first request.last request.reported then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
