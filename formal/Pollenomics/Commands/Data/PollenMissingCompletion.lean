import Pollenomics.Data.PollenFrequencyBounds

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

def evaluateFrequency (request : Request) (claim : Pollenomics.PollenFrequencyBounds.Claim) : Bool :=
  evaluate request && Pollenomics.PollenFrequencyBounds.check request.bins claim

theorem evaluate_frequency (request : Request) (claim : Pollenomics.PollenFrequencyBounds.Claim)
    (bin : Bin) (row : Pair) (selectedBin : request.bins[claim.bin]? = some bin)
    (selectedRow : bin.rows[claim.row]? = some row)
    (accepted : evaluateFrequency request claim = true) (l r : Sample → Bool)
    (admitted : ∀ sample ∈ bin.samples,
      compatible (value sample row.left) (l sample) = true ∧
      compatible (value sample row.right) (r sample) = true) :
    claim.denominator = bin.samples.length ∧
    claim.lowerCompletion = Pollenomics.PollenFrequencyBounds.roster bin.samples row.left row.right Pollenomics.PollenFrequencyBounds.lower ∧
    claim.upperCompletion = Pollenomics.PollenFrequencyBounds.roster bin.samples row.left row.right Pollenomics.PollenFrequencyBounds.upper ∧
    (∀ sample ∈ bin.samples,
      compatible (value sample row.left) (Pollenomics.PollenFrequencyBounds.lower (value sample row.left)) = true ∧
      compatible (value sample row.right) (Pollenomics.PollenFrequencyBounds.lower (value sample row.right)) = true ∧
      compatible (value sample row.left) (Pollenomics.PollenFrequencyBounds.upper (value sample row.left)) = true ∧
      compatible (value sample row.right) (Pollenomics.PollenFrequencyBounds.upper (value sample row.right)) = true) ∧
    claim.minimum ≤ Pollenomics.PollenFrequencyBounds.count bin.samples l r ∧
    Pollenomics.PollenFrequencyBounds.count bin.samples l r ≤ claim.maximum := by
  simp only [evaluateFrequency, Bool.and_eq_true] at accepted
  exact Pollenomics.PollenFrequencyBounds.checked_bounds request.bins claim bin row selectedBin
    selectedRow accepted.2 l r admitted

def run : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  let decoded : Except String (Request × Option Pollenomics.PollenFrequencyBounds.Claim) := do
    let json ← Json.parse input
    let request ← fromJson? json
    let claim ← match json.getObjVal? "frequency" with
      | .error _ => pure none
      | .ok _ => some <$> json.getObjValAs? Pollenomics.PollenFrequencyBounds.Claim "frequency"
    pure (request, claim)
  match decoded with
  | .ok (request, claim) =>
    let accepted := match claim with
      | none => evaluate request
      | some c => evaluateFrequency request c
    if accepted then
      IO.println (if claim.isSome then "frequency-accepted" else "completion-accepted")
      return 0
    else IO.println "rejected"; return 1
  | .error _ => IO.println "rejected"; return 1
end Pollenomics.PollenMissingCompletion.Command

def main : IO UInt32 := Pollenomics.PollenMissingCompletion.Command.run
