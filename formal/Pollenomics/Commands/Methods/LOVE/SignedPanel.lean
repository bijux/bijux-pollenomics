import Pollenomics.Methods.LOVE.SignedPanel

open Lean Pollenomics.LoveSignedPanel

structure Request where
  entries : List Entry
  total : Int
  regionSum : Int
  regionDen : Int
  deriving FromJson

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if check request.entries request.total request.regionSum request.regionDen then
      IO.println "accepted"
      return 0
    else
      IO.println "rejected"
      return 1
  | .error _ =>
    IO.println "rejected"
    return 1
