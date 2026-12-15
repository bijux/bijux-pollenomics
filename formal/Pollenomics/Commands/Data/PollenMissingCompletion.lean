import Pollenomics.Data.PollenMissingCompletion

open Lean Pollenomics.PollenMissingCompletion

namespace Pollenomics.PollenMissingCompletion.Command
structure Request where
  bins : List Bin
  deriving FromJson

def evaluate (request : Request) : Bool :=
  request.bins.length ≤ 128 && request.bins.all (fun bin =>
    bin.samples.length ≤ 128 && bin.rows.length ≤ 8192 &&
      bin.samples.all (fun sample => sample.cells.length ≤ 256) && checkBin bin)

theorem evaluate_row (request : Request) (accepted : evaluate request = true)
    (bin : Bin) (binMember : bin ∈ request.bins) (row : Pair)
    (rowMember : row ∈ bin.rows) (id : Nat) :
    id ∈ row.possibleWitnesses ↔ ∃ s ∈ bin.samples,
      s.id = id ∧ ∃ l r : Bool, compatible (value s row.left) l = true ∧
        compatible (value s row.right) r = true ∧ l = true ∧ r = true := by
  simp only [evaluate, Bool.and_eq_true] at accepted
  have binAccepted := (List.all_eq_true.mp accepted.2) bin binMember
  simp only [Bool.and_eq_true] at binAccepted
  exact checkBin_row bin binAccepted.2 row rowMember id

def run : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String Request := do
    let json ← Json.parse input
    fromJson? json
  match decoded with
  | .ok request =>
    if evaluate request then IO.println "completion-accepted"; return 0
    else IO.println "rejected"; return 1
  | .error _ => IO.println "rejected"; return 1
end Pollenomics.PollenMissingCompletion.Command

def main : IO UInt32 := Pollenomics.PollenMissingCompletion.Command.run
