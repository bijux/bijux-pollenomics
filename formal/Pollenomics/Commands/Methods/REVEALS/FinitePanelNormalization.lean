import Pollenomics.Methods.REVEALS.FinitePanelNormalization

open Lean
open Pollenomics.FinitePanelNormalization

structure PanelRequest where
  entries : List Entry
  scale : Nat
  total : Nat
  deriving FromJson

/-- Read no more than the declared input cap, including one byte for overflow. -/
partial def boundedInput (h : IO.FS.Stream) (buffer : ByteArray) : IO (Option ByteArray) := do
  let part ← h.read 4096
  if part.size == 0 then
    return some buffer
  let next := buffer ++ part
  if next.size > 262144 then
    return none
  boundedInput h next

def tooLarge (value : Nat) : Bool := value.log2 ≥ 4096

def entryTooLarge (e : Entry) : Bool :=
  e.id.utf8ByteSize > 256 ||
    [e.count, e.ppeNum, e.ppeDen, e.depositionNum, e.depositionDen,
      e.weight, e.shareNum, e.shareDen].any tooLarge

def main : IO UInt32 := do
  let some bytes ← boundedInput (← IO.getStdin) ByteArray.empty
    | IO.println "resource_limit"; return 2
  let some input := String.fromUTF8? bytes
    | IO.println "rejected"; return 1
  let decoded : Except String PanelRequest := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .error _ => IO.println "rejected"; return 1
  | .ok request =>
    if request.entries.length > 64 || tooLarge request.scale || tooLarge request.total ||
        request.entries.any entryTooLarge then
      IO.println "resource_limit"
      return 2
    if panelCheck request.entries request.scale request.total then
      IO.println "accepted"
      return 0
    IO.println "rejected"
    return 1
