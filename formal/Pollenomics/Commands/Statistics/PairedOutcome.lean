import Pollenomics.Statistics.PairedOutcome

open Lean
open Pollenomics.PairedOutcome

structure Request where
  codes : List Nat
  wins : Nat
  losses : Nat
  ties : Nat
  missing : Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if check request.codes request.wins request.losses request.ties request.missing then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
