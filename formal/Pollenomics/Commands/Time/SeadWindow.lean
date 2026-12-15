import Pollenomics.Time.SeadWindow

open Lean Pollenomics.SeadWindow

structure WindowRequest where
  intervals : List (Int × Int)
  lower : Int
  upper : Int
  reported : List (Int × Int)
  deriving FromJson

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let decoded : Except String WindowRequest := do
    let json ← Json.parse raw
    fromJson? json
  match decoded with
  | .ok request =>
    if request.intervals.length ≤ 4096 && request.reported.length ≤ 4096 &&
        check request.intervals request.lower request.upper request.reported then
      IO.println "sead-window-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ => IO.println "rejected"; return 1
