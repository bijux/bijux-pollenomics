import Pollenomics.Time.PlaybackPartition

open Lean Pollenomics.PlaybackPartition

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let input : Except String Request := do
    let json ← Json.parse raw
    fromJson? json
  match input with
  | .ok request =>
    if requestCheck request then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
