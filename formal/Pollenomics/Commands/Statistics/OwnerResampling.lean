import Pollenomics.Statistics.OwnerResampling

open Lean
open Pollenomics

structure ResamplingRequest where
  owners : List ResamplingOwner
  rows : List ResamplingRow
  common : Nat
  expected_num : Nat
  expected_den : Nat
  deriving FromJson

structure ResamplingVarianceRequest where
  owners : List ResamplingOwner
  rows : List ResamplingRow
  common : Nat
  expected_num : Nat
  expected_den : Nat
  variance_num : Nat
  variance_den : Nat
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  match Json.parse input with
  | .error _ =>
    IO.println "rejected"
    return 1
  | .ok json =>
    match json.getObjVal? "variance_num", json.getObjVal? "variance_den" with
    | .error _, .error _ =>
      let legacy : Except String ResamplingRequest := fromJson? json
      match legacy with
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
    | _, _ =>
      let extended : Except String ResamplingVarianceRequest := fromJson? json
      match extended with
      | .ok request =>
        if resamplingVarianceCheck request.owners request.rows request.common request.expected_num request.expected_den request.variance_num request.variance_den then
          IO.println "resampling-variance-accepted"
          return 0
        else
          IO.println "rejected"
          return 1
      | .error _ =>
        IO.println "rejected"
        return 1
