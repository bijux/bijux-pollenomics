import Pollenomics.Source.Sead.SourceKeyRangesCodec
open Lean Pollenomics.SeadRanges

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let parsed : Except String Certificate := do
    let json ← Json.parse raw
    fromJson? json
  match parsed with
  | .ok request =>
    if codecCheck request then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
