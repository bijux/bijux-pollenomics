import Pollenomics.Data.CerealWindowWitness.Scoped

open Lean Pollenomics.CerealWindowWitness.Scoped

private def sha256Token (value : String) : Bool :=
  value.length == 64 && value.toList.all ("0123456789abcdef".contains ·)

private def decode (input : String) : Except String Request := do
  if input.utf8ByteSize > 524288 then
    throw "request too large"
  let json ← Json.parse input
  let request : Request ← fromJson? json
  if !(sha256Token request.profile.snapshotSha256 &&
      sha256Token request.profile.responseSha256) then
    throw "malformed profile digest"
  if input.trimAscii.toString != (toJson request).compress then
    throw "request must use the canonical encoding"
  return request

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  match decode input with
  | .error _ =>
    IO.println "malformed-request"
    return 4
  | .ok request =>
    match evaluate request with
    | .accepted =>
      IO.println "cereal-window-pair-accepted"
      return 0
    | .rejected =>
      IO.println "rejected"
      return 1
    | .noPair =>
      IO.println "no-pair-in-roster"
      return 2
    | .emptyRoster =>
      IO.println "empty-roster"
      return 3
