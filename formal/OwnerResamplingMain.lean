import Pollenomics.OwnerResampling

open Lean
open Pollenomics

structure ResamplingRequest where
  owners : List ResamplingOwner
  rows : List ResamplingRow
  common : Nat
  expected_num : Nat
  expected_den : Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String ResamplingRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if resamplingCheck request.owners request.rows request.common request.expected_num request.expected_den then
      IO.println "resampling-accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
